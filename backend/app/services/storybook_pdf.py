from __future__ import annotations

import io
import re
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image as RLImage,
)
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from app.models.storybook import Storybook, StorybookPage
from app.storage.storybooks import StorybookStorage

MARGIN = 18 * mm
CONTENT_WIDTH = A4[0] - 2 * MARGIN
MAX_IMAGE_PIXELS = 1600
JPEG_QUALITY = 85


def storybook_pdf_filename(title: str | None) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", title or "storybook").strip("-._")
    return f"{(slug or 'storybook')[:80]}.pdf"


def _page_path(storage: StorybookStorage, page: StorybookPage | None):
    if page is None or not page.image_storage_key:
        return None
    try:
        path = storage.path(page.image_storage_key)
    except ValueError:
        return None
    return path if path.exists() else None


def _compressed_copy(path: Path, target: Path) -> tuple[int, int]:
    with PILImage.open(path) as image:
        image = image.convert("RGB")
        image.thumbnail((MAX_IMAGE_PIXELS, MAX_IMAGE_PIXELS))
        image.save(target, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        return image.size


def _image_flowable(
    path: Path,
    tmpdir: Path,
    name: str,
    max_width: float,
    max_height: float | None = None,
) -> RLImage:
    target = tmpdir / f"{name}.jpg"
    width_px, height_px = _compressed_copy(path, target)
    width = max_width
    height = width * height_px / max(width_px, 1)
    if max_height is not None and height > max_height:
        height = max_height
        width = height * width_px / max(height_px, 1)
    flowable = RLImage(str(target), width=width, height=height)
    flowable.hAlign = "CENTER"
    return flowable


def build_storybook_pdf(storybook: Storybook, storage: StorybookStorage) -> bytes:
    buffer = io.BytesIO()
    pages = sorted(storybook.pages, key=lambda page: page.page_number)

    title_style = ParagraphStyle(
        "StorybookTitle",
        fontName="Helvetica-Bold",
        fontSize=28,
        leading=33,
        alignment=TA_CENTER,
        textColor="#12223f",
        spaceAfter=12,
    )
    summary_style = ParagraphStyle(
        "StorybookSummary",
        fontName="Helvetica",
        fontSize=12,
        leading=18,
        alignment=TA_CENTER,
        textColor="#4c5563",
        spaceAfter=8,
    )
    body_style = ParagraphStyle(
        "StorybookBody",
        fontName="Helvetica",
        fontSize=13.5,
        leading=20,
        textColor="#22303f",
    )
    label_style = ParagraphStyle(
        "StorybookPageLabel",
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=12,
        textColor="#7767e8",
        spaceBefore=10,
        spaceAfter=4,
    )
    footer_style = ParagraphStyle(
        "StorybookFooter",
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=12,
        alignment=TA_CENTER,
        textColor="#9a7b2d",
    )

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
        title=storybook.title or "Storybook",
        author="StoryMon",
        subject=storybook.summary or "A StoryMon original storybook",
    )

    def _footer(canvas, document) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillGray(0.45)
        canvas.drawString(MARGIN, 10 * mm, "StoryMon")
        canvas.drawRightString(A4[0] - MARGIN, 10 * mm, str(document.page))
        canvas.restoreState()

    with tempfile.TemporaryDirectory(prefix="storymon-pdf-") as tmp:
        tmpdir = Path(tmp)
        story: list = []
        story.append(Spacer(1, 26))
        story.append(Paragraph(escape(storybook.title or "A StoryMon Original"), title_style))
        if storybook.summary:
            story.append(Paragraph(escape(storybook.summary), summary_style))

        cover = next(
            (page for page in pages if page.page_number == storybook.cover_page_number),
            pages[0] if pages else None,
        )
        cover_path = _page_path(storage, cover)
        if cover_path is not None:
            story.append(Spacer(1, 14))
            story.append(
                _image_flowable(cover_path, tmpdir, "cover", CONTENT_WIDTH, max_height=340)
            )
        story.append(Spacer(1, 20))
        story.append(Paragraph("A StoryMon Original", footer_style))

        for page in pages:
            story.append(PageBreak())
            path = _page_path(storage, page)
            if path is not None:
                story.append(
                    _image_flowable(
                        path, tmpdir, f"page-{page.page_number}", CONTENT_WIDTH, max_height=300
                    )
                )
            story.append(Paragraph(f"PAGE {page.page_number}", label_style))
            text = (page.text or "").strip()
            if text:
                story.append(Paragraph(escape(text), body_style))

        doc.build(story, onFirstPage=_footer, onLaterPages=_footer)

    return buffer.getvalue()
