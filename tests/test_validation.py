from unittest.mock import patch

import pytest

from processor import Processor


@pytest.fixture
def validation_data(tmp_path, mock_vector_layer):
    osm = tmp_path / "osm"
    osm.mkdir()
    (osm / "roads.shp").touch()

    adm = tmp_path / "boundary.shp"
    adm.touch()

    params = {
        "osm_folder": str(osm),
        "adm_file": str(adm),
        "field_name": "ref",
        "field_value": "RU-NVS",
        "epsg_text": "10200",
        "output_folder": str(tmp_path / "output"),
    }

    with (
        patch("processor.QgsVectorLayer", return_value=mock_vector_layer),
        patch("processor.QgsCoordinateReferenceSystem") as crs,
        patch("processor.QgsExpression") as expression,
    ):
        crs.fromEpsgId.return_value.isValid.return_value = True
        expression.quotedColumnRef.return_value = '"ref"'
        expression.quotedString.return_value = "'RU-NVS'"
        yield params, mock_vector_layer, crs


def test_valid_inputs(validation_data):
    params, layer, crs = validation_data
    boundary, layers, target_crs, output = Processor.validate(params)

    assert boundary == layer
    assert len(layers) == 1
    assert target_crs == crs.fromEpsgId.return_value
    assert output == params["output_folder"]
    layer.selectByExpression.assert_called_once_with("\"ref\" = 'RU-NVS'")


@pytest.mark.parametrize("value", ["abc", "", "0", "-1"])
def test_invalid_epsg(validation_data, value):
    params, _, _ = validation_data
    params["epsg_text"] = value

    with pytest.raises(ValueError, match="EPSG должен быть"):
        Processor.validate(params)


@pytest.mark.parametrize("count", [0, 3])
def test_invalid_selection(validation_data, count):
    params, layer, _ = validation_data
    layer.selectedFeatureCount.return_value = count

    with pytest.raises(ValueError, match="ровно один объект"):
        Processor.validate(params)


def test_invalid_layer(validation_data):
    params, layer, _ = validation_data
    layer.isValid.return_value = False

    with pytest.raises(ValueError, match="Не удалось открыть слой"):
        Processor.validate(params)


def test_invalid_geometry(validation_data):
    params, layer, _ = validation_data
    layer.geometryType.return_value = 1

    with pytest.raises(ValueError, match="полигональным"):
        Processor.validate(params)


def test_invalid_field(validation_data):
    params, _, _ = validation_data
    params["field_name"] = "missing"

    with pytest.raises(ValueError, match="существующее поле"):
        Processor.validate(params)


def test_empty_attribute(validation_data):
    params, _, _ = validation_data
    params["field_value"] = ""

    with pytest.raises(ValueError, match="Введите значение"):
        Processor.validate(params)


def test_empty_output(validation_data):
    params, _, _ = validation_data
    params["output_folder"] = ""

    with pytest.raises(ValueError, match="Укажите папку результата"):
        Processor.validate(params)
