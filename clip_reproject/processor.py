# -*- coding: utf-8 -*-
import os
import processing

from qgis.core import (
    QgsVectorLayer, QgsProject, QgsMessageLog, Qgis,
    QgsProcessingFeedback
)


class Processor:
    def __init__(self, params, feedback=None):
        self.params = params
        # Если feedback не передан — создаём свой (прогресс будет в правом
        # нижнем углу QGIS)
        self.feedback = feedback or QgsProcessingFeedback()
        self.show_on_map = params.get('show_on_map', True)

    def process(self):
        QgsMessageLog.logMessage(
            "Запуск процесса обработки", 'ClipReproject', Qgis.Info
        )

        osm_folder     = self.params.get('osm_folder')
        adm_file       = self.params.get('adm_file')
        field_name     = self.params.get('field_name')
        field_value    = self.params.get('field_value')
        output_folder  = self.params.get('output_folder')
        epsg           = self.params.get('epsg')
        show_on_map    = self.params.get('show_on_map', True)

        # Открываем слой границ
        adm_layer = QgsVectorLayer(adm_file, "administrative_boundary", "ogr")
        if not adm_layer.isValid():
            raise Exception("Не удалось открыть файл административных границ.")

        # Выделяем нужный объект
        selected = self._get_selected_boundary(adm_layer, field_name, field_value)

        # Целевая CRS: если задан EPSG — берём его, иначе CRS слоя границ
        if epsg:
            from qgis.core import QgsCoordinateReferenceSystem
            target_crs = QgsCoordinateReferenceSystem.fromEpsgId(int(epsg))
            if not target_crs.isValid():
                raise Exception(f"Некорректный EPSG: {epsg}")
        else:
            target_crs = selected.crs()

        if not target_crs.isValid():
            raise Exception("Не удалось определить систему координат.")

        os.makedirs(output_folder, exist_ok=True)

        processed_count = self._process_shp_files(
            osm_folder, selected, target_crs, output_folder, show_on_map
        )

        QgsMessageLog.logMessage(
            f"Обработка завершена. Обработано файлов: {processed_count}",
            'ClipReproject', Qgis.Info
        )
        return processed_count

    def _get_selected_boundary(self, adm_layer, field_name, field_value):
        """Выделяет ровно один объект и возвращает временный слой с ним."""
        field_names = [f.name() for f in adm_layer.fields()]
        if field_name not in field_names:
            raise Exception(f"В слое границ нет поля '{field_name}'.")

        safe_value = field_value.replace("'", "''")
        expression = f'"{field_name}" = \'{safe_value}\''
        adm_layer.selectByExpression(expression)

        count = adm_layer.selectedFeatureCount()
        if count != 1:
            adm_layer.removeSelection()
            raise Exception(
                f"По заданному значению найдено {count} объектов, а нужен ровно 1."
            )

        # Используем feedback и здесь
        return processing.run(
            "native:saveselectedfeatures",
            {"INPUT": adm_layer, "OUTPUT": "TEMPORARY_OUTPUT"},
            feedback=self.feedback
        )["OUTPUT"]

    def _process_shp_files(self, osm_folder, selected, target_crs,
                           output_folder, show_on_map):
        processed_count = 0
        shp_files = [f for f in os.listdir(osm_folder)
                     if f.lower().endswith(".shp")]
        total = len(shp_files)
        if total == 0:
            return 0

        for idx, file_name in enumerate(shp_files, start=1):
            # Проверяем, не нажал ли пользователь «Отмена» в прогрессе
            if self.feedback.isCanceled():
                QgsMessageLog.logMessage(
                    "Обработка отменена пользователем",
                    'ClipReproject', Qgis.Warning
                )
                break

            self.feedback.pushInfo(f"Обработка файла: {file_name}")
            # Общий прогресс: доля файлов + внутренний прогресс алгоритма
            base = int((idx - 1) / total * 100)
            self.feedback.setProgress(base)

            input_path = os.path.join(osm_folder, file_name)
            layer = QgsVectorLayer(input_path, file_name, "ogr")
            if not layer.isValid():
                self.feedback.pushWarning(
                    f"Не удалось открыть {file_name} — пропускаем"
                )
                continue

            base_name = os.path.splitext(file_name)[0]
            clipped_path = os.path.join(output_folder, base_name + "_clip.gpkg")
            final_path   = os.path.join(output_folder, base_name + "_gsk2011.gpkg")

            # --- clip: передаём feedback ---
            processing.run(
                "native:clip",
                {"INPUT": layer, "OVERLAY": selected, "OUTPUT": clipped_path},
                feedback=self.feedback
            )
            # --- reprojectlayer: передаём feedback ---
            processing.run(
                "native:reprojectlayer",
                {"INPUT": clipped_path, "TARGET_CRS": target_crs,
                 "OUTPUT": final_path},
                feedback=self.feedback
            )

            result_layer = QgsVectorLayer(
                final_path, base_name + "_gsk2011", "ogr"
            )
            if result_layer.isValid():
                if show_on_map:
                    QgsProject.instance().addMapLayer(result_layer)
                processed_count += 1

            if os.path.exists(clipped_path):
                try:
                    os.remove(clipped_path)
                except OSError:
                    pass

        self.feedback.setProgress(100)
        return processed_count