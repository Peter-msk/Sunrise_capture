from __future__ import annotations

import os
import re
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional

from PIL import Image
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from ..._shared import APP_NAME
from ..core.app_resources import default_capture_dir
from ..core.logging_service import log_error
from ..core.settings_model import Settings
from ..core.settings_store import ensure_valid_save_dir, save_settings


def _atomic_save_image(img: Image.Image, path: Path, image_format: str, **kwargs) -> Path:
    """Encode beside the destination and publish only a complete image.

    Keep the descriptor returned by ``mkstemp`` open while Pillow encodes the
    image.  Some mapped/network drives allow creation of a temporary file but
    deny an immediate close-and-reopen cycle, which previously surfaced as a
    ``PermissionError`` during Save As.  A short generic prefix also avoids
    inflating already-long destination paths.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = -1
    temporary: Optional[Path] = None
    try:
        fd, temporary_name = tempfile.mkstemp(
            prefix=".sunrise_capture_", suffix=path.suffix or ".tmp", dir=path.parent
        )
        temporary = Path(temporary_name)
        with os.fdopen(fd, "w+b") as stream:
            fd = -1
            img.save(stream, format=image_format, **kwargs)
            stream.flush()
            try:
                os.fsync(stream.fileno())
            except OSError:
                pass
        os.replace(temporary, path)
        return path
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


def _save_with_optional_rgb(img: Image.Image, path: Path, image_format: str, **kwargs) -> Path:
    if image_format.upper() not in {"JPEG", "BMP"} or img.mode in {"RGB", "L"}:
        return _atomic_save_image(img, path, image_format, **kwargs)
    converted = img.convert("RGB")
    try:
        return _atomic_save_image(converted, path, image_format, **kwargs)
    finally:
        converted.close()

def add_border_to_image(img: Image.Image, width: int, color_hex: str) -> Image.Image:
    if width <= 0:
        return img
    color = QColor(color_hex)
    border = Image.new("RGBA", (img.width + width * 2, img.height + width * 2),
                       (color.red(), color.green(), color.blue(), color.alpha()))
    converted = img.convert("RGBA")
    try:
        border.paste(converted, (width, width))
    finally:
        converted.close()
    return border

def _safe_filename_component(text: str, default: str = "Sunrise") -> str:
    text = str(text or "").strip()
    text = re.sub(r'[\\/:*?"<>|]+', "_", text)
    text = re.sub(r"\s+", "_", text).strip(" ._")
    return text[:120] or default

def _mode_slug(source: str) -> str:
    text = str(source or "capture").lower()
    if "area" in text or "영역" in text:
        return "area"
    if "full" in text or "전체" in text:
        return "full"
    if "active" in text or "window" in text or "창" in text:
        return "window"
    if "record" in text or "녹화" in text:
        return "record"
    if "scroll" in text or "스크롤" in text:
        return "scroll"
    if "extract" in text or "추출" in text:
        return "extract"
    if "edit" in text or "편집" in text:
        return "edited"
    return "capture"

def _filename_from_pattern(settings: Settings, ext: str, source: str = "capture", index: int = 0) -> str:
    now = datetime.now()
    prefix = _safe_filename_component(getattr(settings, "file_prefix", "Sunrise") or "Sunrise")
    pattern = str(getattr(settings, "filename_pattern", "") or "{prefix}_{date}_{time}").strip()
    if not pattern:
        pattern = "{prefix}_{date}_{time}"
    if len(pattern) > 160:
        pattern = pattern[:160]

    values = {
        "prefix": prefix,
        "date": now.strftime("%Y%m%d"),
        "time": now.strftime("%H%M%S"),
        "datetime": now.strftime("%Y%m%d_%H%M%S"),
        "mode": _mode_slug(source),
        "index": f"{int(index):03d}",
        "app": APP_NAME,
    }

    # Settings are plain text preferences, not executable templates.  Only known
    # tokens are replaced; unknown braces are converted into safe filename text.
    name = pattern
    for key, value in values.items():
        name = name.replace("{" + key + "}", value)
    name = name.replace("{", "_").replace("}", "_")
    return _safe_filename_component(name, prefix) + "." + ext.lower()

def next_filename(settings: Settings, ext: Optional[str] = None, source: str = "capture") -> Path:
    save_dir = ensure_valid_save_dir(settings)
    if ext is None:
        fmt = settings.image_format.lower()
        ext = "jpg" if fmt in ("jpg", "jpeg") else "png"
    ext = ext.lower().lstrip(".")

    for index in range(0, 1000):
        candidate = save_dir / _filename_from_pattern(settings, ext, source=source, index=index)
        if not candidate.exists():
            return candidate

    fallback = save_dir / f"{_safe_filename_component(getattr(settings, 'file_prefix', 'Sunrise'))}_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.{ext}"
    return fallback

def save_pil_image(img: Image.Image, settings: Settings, force: bool = False, source: str = "capture") -> Optional[Path]:
    if not force and not settings.auto_save:
        return None
    ext = "jpg" if settings.image_format.upper() in ("JPG", "JPEG") else "png"
    path = next_filename(settings, ext, source=source)
    out = img
    owns_out = False
    if settings.add_border:
        out = add_border_to_image(out, settings.border_width, settings.border_color)
        owns_out = out is not img
    try:
        if ext == "jpg":
            _save_with_optional_rgb(out, path, "JPEG", quality=int(settings.jpeg_quality))
        else:
            _atomic_save_image(out, path, "PNG")
        return path
    except Exception as e:
        log_error(f"save_pil_image failed at {path}: {e}")
        try:
            settings.save_dir = str(default_capture_dir())
            fallback = next_filename(settings, ext, source=source)
            if ext == "jpg":
                _save_with_optional_rgb(out, fallback, "JPEG", quality=int(settings.jpeg_quality))
            else:
                _atomic_save_image(out, fallback, "PNG")
            save_settings(settings)
            return fallback
        except Exception as e2:
            log_error(f"save_pil_image fallback failed: {e2}")
            return None
    finally:
        if owns_out:
            try:
                out.close()
            except Exception as exc:
                log_error(f"save_pil_image border cleanup failed: {exc}")

def save_pil_image_jpg_direct(img: Image.Image, settings: Settings, source: str = "area") -> Path:
    """
    영역 지정 후 캡처에서 우클릭 시 지정 경로에 JPG로 바로 저장하기 위한 전용 저장 함수.
    설정의 image_format과 무관하게 JPG로 저장합니다.
    """
    path = next_filename(settings, "jpg", source=source)
    out = img
    owns_out = False
    if settings.add_border:
        out = add_border_to_image(out, settings.border_width, settings.border_color)
        owns_out = out is not img
    try:
        _save_with_optional_rgb(out, path, "JPEG", quality=int(settings.jpeg_quality))
    finally:
        if owns_out:
            out.close()
    return path

def save_as_dialog(parent: QWidget, img: Image.Image, suggested_dir: str) -> Optional[Path]:
    suggested = str(Path(suggested_dir) / f"Sunrise_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
    path, _ = QFileDialog.getSaveFileName(
        parent,
        "다른 이름으로 저장",
        suggested,
        "PNG Image (*.png);;JPEG Image (*.jpg *.jpeg);;BMP Image (*.bmp)"
    )
    if not path:
        return None
    out_path = Path(path)
    try:
        suffix = out_path.suffix.lower()
        if suffix in (".jpg", ".jpeg"):
            _save_with_optional_rgb(img, out_path, "JPEG", quality=92)
        elif suffix == ".bmp":
            _save_with_optional_rgb(img, out_path, "BMP")
        else:
            if out_path.suffix == "":
                out_path = out_path.with_suffix(".png")
            _atomic_save_image(img, out_path, "PNG")
        return out_path
    except PermissionError as exc:
        log_error(f"save_as_dialog permission denied at {out_path}: {exc}")
        QMessageBox.warning(
            parent,
            APP_NAME,
            "선택한 위치에 파일을 저장할 권한이 없습니다.\n"
            "다른 폴더를 선택하거나 해당 드라이브의 쓰기 권한을 확인해 주세요.",
        )
        return None
    except OSError as exc:
        log_error(f"save_as_dialog failed at {out_path}: {exc}")
        QMessageBox.warning(
            parent,
            APP_NAME,
            f"이미지를 저장하지 못했습니다.\n{exc}",
        )
        return None

__all__ = ["add_border_to_image", "next_filename", "save_pil_image", "save_pil_image_jpg_direct", "save_as_dialog"]
