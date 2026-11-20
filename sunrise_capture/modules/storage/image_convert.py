from __future__ import annotations

from PIL import Image
from PySide6.QtGui import QImage, QPixmap

def qimage_to_pil(qimg: QImage) -> Image.Image:
    """Convert QImage without importing NumPy during normal application startup."""
    converted = qimg.convertToFormat(QImage.Format_RGBA8888)
    width = converted.width()
    height = converted.height()
    stride = converted.bytesPerLine()
    payload = bytes(converted.bits())
    image = Image.frombuffer(
        "RGBA",
        (width, height),
        payload,
        "raw",
        "RGBA",
        stride,
        1,
    )
    return image.copy()

def pil_to_qimage(img: Image.Image) -> QImage:
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    data = img.tobytes("raw", "RGBA")
    qimg = QImage(data, img.width, img.height, QImage.Format_RGBA8888)
    return qimg.copy()

def pil_to_pixmap(img: Image.Image) -> QPixmap:
    return QPixmap.fromImage(pil_to_qimage(img))

def pixmap_to_pil(pixmap: QPixmap) -> Image.Image:
    return qimage_to_pil(pixmap.toImage())

__all__ = ["qimage_to_pil", "pil_to_qimage", "pil_to_pixmap", "pixmap_to_pil"]
