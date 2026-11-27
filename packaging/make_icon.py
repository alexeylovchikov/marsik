"""Makes the Windows icon from marsik/assets/icon.png.

Run it again after replacing the PNG:  python packaging/make_icon.py
"""
import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage

ASSETS = Path(__file__).resolve().parent.parent / "marsik" / "assets"
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def main():
    application = QGuiApplication.instance() or QGuiApplication(sys.argv)
    source = QImage(str(ASSETS / "icon.png"))
    if source.isNull():
        raise SystemExit("icon.png cannot be read")

    images = []
    for size in SIZES:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        source.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                      Qt.TransformationMode.SmoothTransformation).save(buffer, "PNG")
        images.append(bytes(buffer.data()))

    # An ICO file is a small directory followed by the images; PNG data is
    # allowed inside since Windows Vista
    offset = 6 + 16 * len(images)
    directory = struct.pack("<HHH", 0, 1, len(images))
    for size, data in zip(SIZES, images):
        directory += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    (ASSETS / "icon.ico").write_bytes(directory + b"".join(images))
    del application


if __name__ == "__main__":
    main()
