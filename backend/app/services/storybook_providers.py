from __future__ import annotations

import hashlib
import io
from typing import ClassVar, Protocol

from PIL import Image, ImageDraw, ImageFilter

from app.core.config import settings


class ImageGenerationError(Exception):
    """Raised when an image provider cannot return a usable image."""


class ImageProvider(Protocol):
    name: str
    model: str
    cost_per_image: float

    def generate(
        self,
        prompt: str,
        references: list[bytes] | None = None,
        aspect_ratio: str = "1:1",
    ) -> bytes: ...


def _mime_for(data: bytes) -> str:
    if data[:8].startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "image/jpeg"


class NanoBananaImageProvider:
    name = "gemini"
    cost_per_image = 0.039

    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model
        self._client = None

    def _get_client(self):
        if self._client is None:
            from google import genai

            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def generate(
        self,
        prompt: str,
        references: list[bytes] | None = None,
        aspect_ratio: str = "1:1",
    ) -> bytes:
        from google.genai import types

        contents: list = [prompt]
        for reference in (references or [])[:3]:
            contents.append(
                types.Part.from_bytes(data=reference, mime_type=_mime_for(reference))
            )
        config = types.GenerateContentConfig(
            response_modalities=["TEXT", "IMAGE"],
            image_config=types.ImageConfig(aspect_ratio=aspect_ratio),
        )
        try:
            response = self._get_client().models.generate_content(
                model=self.model, contents=contents, config=config
            )
        except Exception as error:
            raise ImageGenerationError(f"Nano Banana request failed: {error}") from error

        for candidate in response.candidates or []:
            content = getattr(candidate, "content", None)
            for part in getattr(content, "parts", None) or []:
                inline = getattr(part, "inline_data", None)
                if inline is not None and inline.data:
                    return inline.data
        finish = getattr(response.candidates[0], "finish_reason", None) if response.candidates else None
        raise ImageGenerationError(f"Nano Banana returned no image (finish_reason={finish})")


class LocalImageProvider:
    """Deterministic offline illustrator used for development and tests."""

    name = "local"
    model = "local-gradient"
    cost_per_image = 0.0

    _SIZES: ClassVar[dict[str, tuple[int, int]]] = {
        "1:1": (768, 768),
        "4:3": (896, 672),
        "3:4": (672, 896),
        "16:9": (896, 504),
    }

    def generate(
        self,
        prompt: str,
        references: list[bytes] | None = None,
        aspect_ratio: str = "1:1",
    ) -> bytes:
        width, height = self._SIZES.get(aspect_ratio, (768, 768))
        digest = hashlib.sha256(prompt.encode("utf-8")).digest()
        top = (digest[0], digest[1], digest[2])
        bottom = (digest[3], digest[4], digest[5])
        image = Image.new("RGB", (width, height))
        draw = ImageDraw.Draw(image)
        for y in range(height):
            ratio = y / max(height - 1, 1)
            color = tuple(
                int(top[i] * (1 - ratio) + bottom[i] * ratio) for i in range(3)
            )
            draw.line([(0, y), (width, y)], fill=color)

        overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        overlay_draw = ImageDraw.Draw(overlay)
        for index in range(6):
            cx = (digest[(index * 3) % 32] / 255) * width
            cy = (digest[(index * 3 + 1) % 32] / 255) * height
            radius = 40 + (digest[(index * 3 + 2) % 32] / 255) * width * 0.28
            tone = (
                digest[(index + 5) % 32],
                digest[(index + 9) % 32],
                digest[(index + 13) % 32],
                70,
            )
            overlay_draw.ellipse(
                [cx - radius, cy - radius, cx + radius, cy + radius], fill=tone
            )
        overlay = overlay.filter(ImageFilter.GaussianBlur(radius=width // 16))
        image = Image.alpha_composite(image.convert("RGBA"), overlay)

        if references:
            try:
                thumb = Image.open(io.BytesIO(references[0])).convert("RGB")
                thumb.thumbnail((width // 3, height // 3))
                mask = Image.new("L", thumb.size, 0)
                ImageDraw.Draw(mask).ellipse([0, 0, thumb.size[0], thumb.size[1]], fill=210)
                image.paste(thumb, (width - thumb.size[0] - 24, 24), mask)
            except Exception:  # noqa: BLE001, S110 - references are best effort
                pass

        buffer = io.BytesIO()
        image.convert("RGB").save(buffer, format="PNG")
        return buffer.getvalue()


def build_image_provider(force_local: bool = False) -> ImageProvider:
    if (
        not force_local
        and settings.gemini_api_key
        and settings.storybook_provider in {"auto", "gemini"}
    ):
        return NanoBananaImageProvider(settings.gemini_api_key, settings.nano_banana_model)
    return LocalImageProvider()


def to_png(data: bytes) -> bytes:
    try:
        image = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception as error:
        raise ImageGenerationError(f"Provider returned an unreadable image: {error}") from error
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
