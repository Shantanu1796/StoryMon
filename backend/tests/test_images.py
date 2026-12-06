import io

import pillow_heif
import pytest
from PIL import Image

from app.services.images import UnsupportedImage, normalize_tags, process_upload

pillow_heif.register_heif_opener()


def make_image(fmt="JPEG", size=(640, 480), color="red"):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format=fmt)
    return buffer.getvalue()


def test_jpeg_processing_creates_webp_variants():
    result = process_upload(make_image())
    assert result.mime_type == "image/jpeg"
    assert result.extension == ".jpg"
    assert result.width == 640
    assert result.height == 480
    display = Image.open(io.BytesIO(result.display))
    assert display.format == "WEBP"
    assert max(display.size) <= 2000
    thumb = Image.open(io.BytesIO(result.thumb))
    assert thumb.format == "WEBP"
    assert thumb.size == (400, 400)


def test_png_and_webp_are_accepted():
    assert process_upload(make_image("PNG")).mime_type == "image/png"
    assert process_upload(make_image("WEBP")).mime_type == "image/webp"


def test_heic_is_accepted():
    result = process_upload(make_image("HEIF", size=(64, 48)))
    assert result.mime_type == "image/heic"
    assert result.extension == ".heic"
    assert result.display


def test_invalid_data_is_rejected():
    with pytest.raises(UnsupportedImage):
        process_upload(b"not an image")


def test_tags_are_normalized():
    assert normalize_tags(" Beach, SUMMER, beach ,,  ") == ["beach", "summer"]
    assert normalize_tags(None) == []
