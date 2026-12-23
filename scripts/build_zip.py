"""Сборка установочного ZIP-архива плагина QGIS."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

PLUGIN_DIR = Path(__file__).resolve().parents[1]
BUILD_DIR = PLUGIN_DIR / "dist"

INCLUDE = [
    "__init__.py",
    "clip_reproject.py",
    "clip_reproject_dialog.py",
    "clip_reproject_dialog_base.ui",
    "processor.py",
    "error_handling.py",
    "metadata.txt",
    "icon.png",
]


def _read_version() -> str:
    """Получает версию плагина из metadata.txt."""
    metadata = (PLUGIN_DIR / "metadata.txt").read_text(encoding="utf-8")
    for line in metadata.splitlines():
        if line.startswith("version="):
            return line.split("=", 1)[1].strip()
    raise ValueError("Версия плагина не указана")


def build():
    """Создаёт архив для установки плагина в QGIS."""
    BUILD_DIR.mkdir(exist_ok=True)
    version = _read_version()
    archive = BUILD_DIR / f"clip_reproject-{version}.zip"

    with ZipFile(archive, "w", ZIP_DEFLATED) as zf:
        for name in INCLUDE:
            zf.write(PLUGIN_DIR / name, f"clip_reproject/{name}")

        for qm in sorted((PLUGIN_DIR / "i18n").glob("*.qm")):
            zf.write(qm, f"clip_reproject/i18n/{qm.name}")

    print(f"Собран: {archive.name} ({archive.stat().st_size / 1024:.1f} КБ)")


if __name__ == "__main__":
    build()
