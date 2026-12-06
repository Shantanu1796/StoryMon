from __future__ import annotations

import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.story import Story
from app.models.storybook import Storybook, StorybookPage
from app.services.storybook_events import StorybookEventEmitter
from app.services.storybook_planner import (
    PagePlan,
    StorybookContext,
    StorybookPlan,
    StorybookPlanner,
    build_planner,
)
from app.services.storybook_providers import (
    ImageGenerationError,
    ImageProvider,
    build_image_provider,
    to_png,
)
from app.storage.storybooks import StorybookStorage, get_storybook_storage


class StorybookGenerationError(Exception):
    """Raised when the pipeline cannot finish a storybook."""


def _normalize_pages(plan: StorybookPlan, limit: int) -> list[PagePlan]:
    ordered = sorted(plan.pages, key=lambda page: page.page_number)
    deduped: list[PagePlan] = []
    seen: set[int] = set()
    for page in ordered:
        if page.page_number in seen:
            continue
        seen.add(page.page_number)
        deduped.append(page)
    deduped = deduped[: max(1, limit)]
    normalized: list[PagePlan] = []
    for index, page in enumerate(deduped, start=1):
        normalized.append(
            PagePlan(
                page_number=index,
                text=page.text.strip(),
                image_prompt=page.image_prompt.strip(),
            )
        )
    return normalized


class StorybookPipeline:
    def __init__(
        self,
        db: Session,
        storage: StorybookStorage | None = None,
        provider: ImageProvider | None = None,
        planner: StorybookPlanner | None = None,
    ) -> None:
        self.db = db
        self.storage = storage or get_storybook_storage()
        self.provider = provider or build_image_provider()
        self.planner = planner or build_planner()

    def run(
        self,
        storybook: Storybook,
        story: Story,
        context: StorybookContext,
        emit: StorybookEventEmitter,
    ) -> None:
        emit(
            "agent.started",
            agent="supervisor",
            title="Story Sprout is planning your book",
            payload={"pages": context.page_count, "photos": len(context.reference_images)},
        )
        plan = self.planner.plan(context, emit)
        limit = max(1, min(context.page_count, settings.storybook_max_pages))
        pages = _normalize_pages(plan, limit)
        if not pages:
            raise StorybookGenerationError("The agent did not produce any pages")

        storybook.title = (plan.title or context.story_title or story.title)[:200]
        storybook.summary = plan.summary
        storybook.style_guide = plan.style_guide
        storybook.page_count = len(pages)
        storybook.provider = self.provider.name
        storybook.model = self.provider.model
        storybook.cover_page_number = plan.cover_page_number or 1
        if storybook.cover_page_number > len(pages):
            storybook.cover_page_number = 1
        self.db.commit()

        emit(
            "plan.updated",
            agent="story_architect",
            title=storybook.title,
            payload={
                "summary": plan.summary,
                "pages": len(pages),
                "style_guide": plan.style_guide,
            },
        )

        for page_plan in pages:
            self._render_page(storybook, page_plan, context, emit)

        story.content = "\n\n".join(page.text for page in pages)
        story.status = "ready"
        storybook.status = "completed"
        self.db.commit()

        emit(
            "storybook.completed",
            agent="book_assembler",
            title="Your storybook is ready",
            payload={
                "storybook_id": storybook.id,
                "pages": len(pages),
                "cover_page_number": storybook.cover_page_number,
                "cost_estimate": round(storybook.cost_estimate, 4),
            },
        )

    def _render_page(
        self,
        storybook: Storybook,
        page_plan: PagePlan,
        context: StorybookContext,
        emit: StorybookEventEmitter,
    ) -> None:
        page = self.db.scalar(
            select(StorybookPage).where(
                StorybookPage.storybook_id == storybook.id,
                StorybookPage.page_number == page_plan.page_number,
            )
        )
        if page is None:
            page = StorybookPage(
                storybook_id=storybook.id,
                page_number=page_plan.page_number,
            )
            self.db.add(page)
        page.text = page_plan.text
        page.prompt = page_plan.image_prompt
        page.status = "rendering"
        self.db.commit()

        emit(
            "page.generating",
            agent="page_illustrator",
            title=f"Painting page {page_plan.page_number}",
            payload={"page_number": page_plan.page_number, "prompt": page_plan.image_prompt[:400]},
        )

        data = self._illustrate(page_plan, context, emit)
        key = StorybookStorage.page_key(storybook.id, page_plan.page_number)
        self.storage.save(key, data)
        page.image_storage_key = key
        page.status = "ready"
        storybook.cost_estimate = round(
            storybook.cost_estimate + self.provider.cost_per_image, 4
        )
        self.db.commit()

        emit(
            "page.ready",
            agent="page_illustrator",
            title=f"Page {page_plan.page_number} is illustrated",
            payload={"page_number": page_plan.page_number, "image_key": key},
        )

    def _illustrate(
        self,
        page_plan: PagePlan,
        context: StorybookContext,
        emit: StorybookEventEmitter,
    ) -> bytes:
        retries = max(0, settings.storybook_max_image_retries)
        last_error: Exception | None = None
        for attempt in range(retries + 1):
            emit(
                "tool.started",
                agent="page_illustrator",
                title=f"Nano Banana attempt {attempt + 1} for page {page_plan.page_number}",
                payload={"model": self.provider.model, "attempt": attempt + 1},
            )
            prompt = page_plan.image_prompt
            if attempt > 0:
                prompt = (
                    prompt
                    + " Simplify the composition, keep every character consistent with the "
                    "reference photos, and do not render any text."
                )
            try:
                raw = self.provider.generate(
                    prompt, context.reference_images, aspect_ratio="4:3"
                )
                data = to_png(raw)
                emit(
                    "tool.finished",
                    agent="page_illustrator",
                    title=f"Page {page_plan.page_number} generated",
                    payload={"attempt": attempt + 1, "bytes": len(data)},
                )
                return data
            except ImageGenerationError as error:
                last_error = error
                emit(
                    "tool.finished",
                    agent="page_illustrator",
                    title=f"Attempt {attempt + 1} failed",
                    payload={"error": str(error)[:300]},
                )
                if attempt < retries:
                    time.sleep(0.2)
        raise StorybookGenerationError(
            f"Could not illustrate page {page_plan.page_number}: {last_error}"
        )
