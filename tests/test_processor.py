from unittest.mock import MagicMock, patch

import pytest

from processor import Processor


def test_clip_and_reproject(mock_processing_run, mock_vector_layer, tmp_path):
    layers = [
        ("roads.shp", MagicMock()),
        ("buildings.shp", MagicMock()),
    ]
    progress = MagicMock()
    params = {"show_results": True}

    with (
        patch.object(
            Processor,
            "validate",
            return_value=(mock_vector_layer, layers, MagicMock(), str(tmp_path)),
        ),
        patch("processor.QgsVectorLayer", return_value=mock_vector_layer),
        patch("processor.QgsProject") as project,
    ):
        project.instance().mapLayers.return_value = {}
        result = Processor.process(params, progress)

    assert result == 2
    assert mock_processing_run.run.call_count == 5
    progress.setValue.assert_called_with(100)

    algorithms = [call.args[0] for call in mock_processing_run.run.call_args_list]
    assert algorithms == [
        "native:saveselectedfeatures",
        "native:clip",
        "native:reprojectlayer",
        "native:clip",
        "native:reprojectlayer",
    ]


def test_invalid_result(mock_processing_run, mock_vector_layer, tmp_path):
    mock_vector_layer.isValid.return_value = False
    layers = [("roads.shp", MagicMock())]

    with (
        patch.object(
            Processor,
            "validate",
            return_value=(MagicMock(), layers, MagicMock(), str(tmp_path)),
        ),
        patch.object(Processor, "_remove_project_layers"),
        patch("processor.QgsVectorLayer", return_value=mock_vector_layer),
        pytest.raises(ValueError, match="Не удалось открыть результат"),
    ):
        Processor.process({"show_results": False})


def test_remove_project_layers(tmp_path):
    path = str(tmp_path / "result.gpkg")
    layer = MagicMock()
    layer.source.return_value = path

    with patch("processor.QgsProject") as project:
        project.instance().mapLayers.return_value = {"layer1": layer}
        Processor._remove_project_layers(path)
        project.instance().removeMapLayers.assert_called_once_with(["layer1"])
