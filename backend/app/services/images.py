from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import UTC, datetime

import pillow_heif
from PIL import Image, ImageOps, UnidentifiedImageError

pillow_heif.register_heif_opener()
Image.MAX_IMAGE_PIXELS = 50_000_000

FORMATS = {
    "JPEG": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
    "WEBP": ("image/webp", ".webp"),
    "HEIF": ("image/heic", ".heic"),
    "HEIC": ("image/heic", ".heic"),
}


class UnsupportedImage(ValueError):
    """Raised when an upload cannot be decoded or is not an allowed image."""


@dataclass(frozen=True)
class ProcessedImage:
    mime_type: str
    extension: str
    width: int
    height: int
    taken_at: datetime
    display: bytes
    thumb: bytes


def _webp(image: Image.Image, quality: int) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="WEBP", quality=quality)
    return buffer.getvalue()


def _rgb(image: Image.Image) -> Image.Image:
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        background = Image.new("RGB", image.size, "white")
        rgba = image.convert("RGBA")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def _taken_at(image: Image.Image) -> datetime:
    raw = image.getexif().get(36867)
    if isinstance(raw, str):
        try:
            return datetime.strptime(raw, "%Y:%m:%d %H:%M:%S").replace(tzinfo=UTC)
        except ValueError:
            pass
    return datetime.now(UTC)


def process_upload(data: bytes, taken_at: datetime | None = None) -> ProcessedImage:
    try:
        with Image.open(io.BytesIO(data)) as probe:
            pillow_format = (probe.format or "").upper()
            probe.verify()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as error:
        raise UnsupportedImage("The file is not a supported image.") from error

    if pillow_format not in FORMATS:
        raise UnsupportedImage("Supported formats are JPEG, PNG, WebP, and HEIC.")

    mime_type, extension = FORMATS[pillow_format]
    with Image.open(io.BytesIO(data)) as image:
        image = ImageOps.exif_transpose(image)
        width, height = image.size
        if width * height > 50_000_000:
            raise UnsupportedImage("The image is too large.")
        rgb = _rgb(image)
        display = rgb.copy()
        display.thumbnail((2000, 2000), Image.Resampling.LANCZOS)
        thumb = ImageOps.fit(rgb, (400, 400), method=Image.Resampling.LANCZOS)
        return ProcessedImage(
            mime_type=mime_type,
            extension=extension,
            width=width,
            height=height,
            taken_at=taken_at or _taken_at(image),
            display=_webp(display, 85),
            thumb=_webp(thumb, 80),
        )


def normalize_tags(raw: str | list[str] | None) -> list[str]:
    if raw is None:
        return []
    items = raw if isinstance(raw, list) else raw.split(",")
    result: list[str] = []
    seen: set[str] = set()
    for item in items:
        tag = str(item).strip().lower()[:40]
        if not tag or tag in seen:
            continue
        seen.add(tag)
        result.append(tag)
        if len(result) == 20:
            break
    return result
