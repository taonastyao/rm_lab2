import sys
from unittest.mock import MagicMock, patch

import pytest

for module in (
    "qgis",
    "qgis.core",
    "qgis.gui",
    "qgis.analysis",
    "processing",
    "PyQt5",
    "PyQt5.QtWidgets",
    "PyQt5.QtCore",
    "PyQt5.QtGui",
):
    sys.modules[module] = MagicMock()

sys.modules["qgis.core"].QgsWkbTypes.PolygonGeometry = 2


@pytest.fixture
def mock_processing_run():
    """Имитация выполнения геообработки."""
    with patch("processor.processing") as mock_proc:
        mock_proc.run.return_value = {"OUTPUT": "/tmp/result.gpkg"}
        yield mock_proc


@pytest.fixture
def mock_vector_layer():
    """Имитация векторного слоя QGIS."""
    layer = MagicMock()
    layer.isValid.return_value = True
    layer.geometryType.return_value = 2
    layer.selectedFeatureCount.return_value = 1
    layer.crs.return_value.isValid.return_value = True
    layer.crs.return_value.authid.return_value = "EPSG:4326"

    field = MagicMock()
    field.name.return_value = "ref"
    layer.fields.return_value = [field]

    return layer
