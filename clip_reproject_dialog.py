# -*- coding: utf-8 -*-
import os

from qgis.PyQt import uic
from qgis.PyQt.QtWidgets import (
    QDialog, QMessageBox, QDialogButtonBox
)
from qgis.PyQt.QtGui import QIntValidator
from qgis.core import (
    QgsVectorLayer, QgsCoordinateReferenceSystem, QgsWkbTypes
)

FORM_CLASS, _ = uic.loadUiType(
    os.path.join(os.path.dirname(__file__), 'clip_reproject_dialog_base.ui'),
    from_imports=True,
    import_from='clip_reproject')


class ClipReprojectDialog(QDialog, FORM_CLASS):
    def __init__(self, parent=None):
        super(ClipReprojectDialog, self).__init__(parent)
        self.setupUi(self)

        # EPSG: разрешаем вводить только цифры (QIntValidator)
        self.lineEdit_epsg.setValidator(QIntValidator(1, 999999, self))

        # Подключаем сигналы всех полей к пересчёту валидации
        self.mQgsFileWidget.fileChanged.connect(self._update_ok_state)
        self.mQgsFileWidget_2.fileChanged.connect(self._update_ok_state)
        self.mQgsFileWidget_3.fileChanged.connect(self._update_ok_state)
        self.lineEdit_4.textChanged.connect(self._update_ok_state)
        self.lineEdit_5.textChanged.connect(self._update_ok_state)
        self.lineEdit_epsg.textChanged.connect(self._update_ok_state)

        # Сразу блокируем OK (форма пустая)
        self.button_box.button(QDialogButtonBox.Ok).setEnabled(False)

    # ---------- ВСЕ ПРОВЕРКИ ИЗ ЗАДАНИЯ ----------
    def validate_all(self):
        """Возвращает (ok: bool, message: str)."""
        osm_folder = self.mQgsFileWidget.filePath()
        adm_file = self.mQgsFileWidget_2.filePath()
        output_folder = self.mQgsFileWidget_3.filePath()
        field_name = self.lineEdit_4.text().strip()
        field_value = self.lineEdit_5.text().strip()
        epsg_text = self.lineEdit_epsg.text().strip()

        # 1. osmDir существует и содержит хотя бы один *.shp
        if not osm_folder or not os.path.isdir(osm_folder):
            return False, "Папка с SHP-файлами не существует."
        shp_files = [f for f in os.listdir(osm_folder) if f.lower().endswith('.shp')]
        if not shp_files:
            return False, "В указанной папке нет ни одного .shp файла."

        # 2. admShp существует и открывается как QgsVectorLayer
        if not adm_file or not os.path.isfile(adm_file):
            return False, "Файл административных границ не найден."
        adm_layer = QgsVectorLayer(adm_file, "adm_check", "ogr")
        if not adm_layer.isValid():
            return False, "Не удалось открыть слой административных границ (файл повреждён или неполный)."

        # 3. Геометрия — полигон
        if adm_layer.geometryType() != QgsWkbTypes.PolygonGeometry:
            return False, "Слой администрации должен быть полигональным."

        # 3b. CRS административного слоя валиден
        adm_crs = adm_layer.crs()
        if not adm_crs.isValid():
            return False, "Не удалось определить систему координат слоя границ."

        # 3c. CRS совпадает у всех SHP
        for shp in shp_files:
            osm_layer = QgsVectorLayer(os.path.join(osm_folder, shp), "osm_check", "ogr")
            if osm_layer.isValid() and osm_layer.crs() != adm_crs:
                return False, (f"CRS файла '{shp}' не совпадает с CRS "
                               f"административного слоя.")

        # 4. Поле атрибута существует
        field_names = [f.name() for f in adm_layer.fields()]
        if field_name not in field_names:
            return False, (f"Поле '{field_name}' не найдено. "
                           f"Доступные поля: {', '.join(field_names)}")

        # 5. Значение не пустое + ровно 1 объект
        if not field_value:
            return False, "Значение фильтра не может быть пустым."
        safe_value = field_value.replace("'", "''")
        expr = f'"{field_name}" = \'{safe_value}\''
        adm_layer.selectByExpression(expr)
        count = adm_layer.selectedFeatureCount()
        adm_layer.removeSelection()  # не оставляем выделение
        if count != 1:
            return False, (f"По запросу «{field_name} = {field_value}» найдено "
                           f"{count} объектов, а нужен ровно 1.")

        # 6. EPSG — целое число
        try:
            epsg = int(epsg_text)
        except (ValueError, TypeError):
            return False, "EPSG должен быть целым числом."

        # 7. CRS по EPSG создаётся
        if not QgsCoordinateReferenceSystem.fromEpsgId(epsg).isValid():
            return False, f"Не существует системы координат с кодом EPSG:{epsg}."

        # 8. resultDir создаётся и доступен на запись
        if not output_folder:
            return False, "Не указана папка для результатов."
        try:
            os.makedirs(output_folder, exist_ok=True)
        except OSError as e:
            return False, f"Не удалось создать папку результатов: {e}"
        test_file = os.path.join(output_folder, ".write_test")
        try:
            with open(test_file, "w") as f:
                f.write("test")
            os.remove(test_file)
        except OSError:
            return False, "В папке результатов нет прав на запись."

        return True, ""

    # ---------- ОБНОВЛЕНИЕ КНОПКИ И МЕТКИ ----------
    def _update_ok_state(self):
        ok, message = self.validate_all()
        self.button_box.button(QDialogButtonBox.Ok).setEnabled(ok)
        if ok:
            self.label_error.setText("")
        else:
            self.label_error.setStyleSheet("color: #cc0000;")
            self.label_error.setText(message)

    # ---------- ПОДТВЕРЖДЕНИЕ ----------
    def accept(self):
        ok, message = self.validate_all()
        if not ok:
            QMessageBox.warning(self, "Ошибка валидации", message)
            return
        super(ClipReprojectDialog, self).accept()