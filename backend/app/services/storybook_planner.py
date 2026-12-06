from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from typing import Any, ClassVar, Protocol

from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.storybook_events import EventSink


@dataclass
class StorybookContext:
    storybook_id: str
    owner_id: str
    story_title: str
    child: str
    theme: str
    answers: dict[str, Any]
    page_count: int
    reference_images: list[bytes] = field(default_factory=list)


class PagePlan(BaseModel):
    page_number: int = Field(description="1-based page number")
    text: str = Field(description="Two to four sentences of story text for this page")
    image_prompt: str = Field(
        description="Detailed illustration prompt for this page, describing scene and characters"
    )


class StorybookPlan(BaseModel):
    title: str = Field(description="A warm, specific storybook title")
    summary: str = Field(description="One short paragraph describing the story")
    style_guide: str = Field(description="Consistent illustration style for every page")
    cover_page_number: int = Field(default=1)
    pages: list[PagePlan]


class StorybookPlanner(Protocol):
    def plan(self, context: StorybookContext, emit: EventSink) -> StorybookPlan: ...


def _answer(context: StorybookContext, key: str, default: str) -> str:
    value = context.answers.get(key)
    return value.strip() if isinstance(value, str) and value.strip() else default


def _image_prompt(scene: str, context: StorybookContext) -> str:
    mood = _answer(context, "mood", "warm and playful")
    theme = context.theme or "a magical story world"
    return (
        f"Children's storybook illustration in a {theme} setting with a {mood} mood. "
        f"{scene} Keep the same characters' faces, hair, and outfits as the reference photos. "
        "Warm gouache textures, soft cinematic lighting, gentle detail, no text."
    )


class TemplatePlanner:
    """Deterministic planner used offline and as the deep-agent fallback."""

    def plan(self, context: StorybookContext, emit: EventSink) -> StorybookPlan:
        hero = context.child or _answer(context, "hero", "our hero")
        people = _answer(context, "people", "a loyal friend")
        place = _answer(context, "place", "a secret garden")
        treasure = _answer(context, "object", "a small glowing treasure")
        lesson = _answer(context, "lesson", "kindness")
        ending = _answer(context, "ending", "Adventure always finds us together.")
        theme = context.theme or "Enchanted Forest"

        emit(
            "agent.started",
            agent="photo_analyst",
            title=f"Studying {len(context.reference_images)} photo(s)",
        )
        emit(
            "agent.thought",
            agent="photo_analyst",
            title="Noting faces, outfits, and settings so the art stays consistent.",
            payload={"photos": len(context.reference_images)},
        )
        emit(
            "agent.started",
            agent="story_architect",
            title="Shaping the emotional arc",
        )
        emit(
            "agent.thought",
            agent="story_architect",
            title=f"Casting {hero} as the lead and weaving in {lesson}.",
            payload={"lesson": lesson},
        )
        emit(
            "agent.started",
            agent="art_director",
            title="Locking a consistent illustrated style",
        )

        beats = [
            (
                (
                    f"In a world wrapped in the {theme}, {hero} woke with a flutter of "
                    "curiosity. Today felt different - like the trees themselves were "
                    "whispering a secret."
                ),
                f"{hero} waking up in a {theme} world, morning light, curious expression.",
            ),
            (
                (
                    f"{hero} set off with {people}, and together they followed a trail of "
                    f"golden light all the way to {place}."
                ),
                f"{hero} and {people} walking a golden trail toward {place}.",
            ),
            (
                (
                    f"At {place}, they found {treasure}, glowing softly as if it had been "
                    "waiting just for them."
                ),
                f"{hero} and {people} discovering {treasure} at {place}, glowing softly.",
            ),
            (
                (
                    "But a gentle problem appeared: the light began to fade, and the way home "
                    f"grew dim. {hero} felt a small wobble of worry."
                ),
                f"{hero} looking worried as the light fades around {place}, {people} close by.",
            ),
            (
                (
                    f"Remembering that {lesson}, {hero} took a slow breath and reached out a "
                    f"hand. {people} stood close, lending courage."
                ),
                f"{hero} taking a brave breath and reaching out, {people} supporting them.",
            ),
            (
                (
                    "Together they shared the glow - a little for the path, a little for a "
                    "stranger, and a little to keep. The world brightened page by page."
                ),
                f"{hero} and {people} sharing the glowing light, the world brightening around them.",
            ),
            (
                (
                    f"By evening, {place} sparkled again, and everyone danced in the warm light "
                    "of a day well spent."
                ),
                f"A joyful celebration at {place} in the evening, {hero} and {people} dancing.",
            ),
            (
                (
                    f'As stars appeared, {hero} whispered, "{ending}" And somewhere in the '
                    "quiet, the adventure smiled back."
                ),
                f"{hero} under a starry sky whispering goodnight, {people} beside them, calm and warm.",
            ),
        ]

        count = max(1, min(context.page_count, settings.storybook_max_pages))
        selected = beats if count >= len(beats) else beats[: count - 1] + [beats[-1]]
        pages = [
            PagePlan(
                page_number=index + 1,
                text=text,
                image_prompt=_image_prompt(scene, context),
            )
            for index, (text, scene) in enumerate(selected[:count])
        ]

        plan = StorybookPlan(
            title=context.story_title or f"{hero}'s {theme} Adventure",
            summary=(
                f"{hero} and {people} follow a trail of light through {place}, learning that "
                f"{lesson} can brighten even the dimmest path."
            ),
            style_guide=(
                f"Warm gouache storybook art, {theme} palette, soft cinematic light, "
                "consistent character faces from the reference photos, no text in images."
            ),
            cover_page_number=1,
            pages=pages,
        )
        emit(
            "plan.updated",
            agent="story_architect",
            title=f"Planned {len(pages)} pages",
            payload={"title": plan.title, "pages": len(pages)},
        )
        return plan


def _message_text(message: Any) -> str:
    content = getattr(message, "content", message)
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
            elif getattr(block, "text", None):
                parts.append(str(block.text))
        return "\n".join(part for part in parts if part).strip()
    return ""


def _parse_plan(value: Any) -> StorybookPlan | None:
    if isinstance(value, StorybookPlan):
        return value
    if isinstance(value, dict):
        try:
            return StorybookPlan.model_validate(value)
        except Exception:  # noqa: BLE001
            return None
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("```"):
            text = text.strip("`")
            text = text.removeprefix("json")
        try:
            return StorybookPlan.model_validate(json.loads(text))
        except Exception:  # noqa: BLE001
            return None
    return None


class DeepAgentPlanner:
    """Plans a storybook with a deepagents supervisor and isolated subagents."""

    SUBAGENTS: ClassVar[list[dict[str, str]]] = [
        {
            "name": "story_architect",
            "description": "Turns family details into a warm, age-appropriate page-by-page story.",
            "system_prompt": (
                "You are a children's story architect. Write a complete page-by-page story. "
                "Keep every page to 2-4 gentle sentences. Use the hero's name often, include "
                "the companion and special place, and weave in the requested lesson without "
                "preaching. Build a clear beginning, middle, and warm ending."
            ),
        },
        {
            "name": "art_director",
            "description": "Defines a consistent visual style and illustration prompt per page.",
            "system_prompt": (
                "You are a children's book art director. Define one consistent illustration "
                "style (medium, palette, lighting) and write a vivid illustration prompt for "
                "every page. Prompts must describe the scene and characters and explicitly keep "
                "faces, hair, and outfits consistent with the reference photos. Never include "
                "text or lettering in the image."
            ),
        },
    ]

    def plan(self, context: StorybookContext, emit: EventSink) -> StorybookPlan:
        try:
            notes = self._describe_references(context, emit)
            return asyncio.run(self._run_agent(context, notes, emit))
        except Exception as error:  # noqa: BLE001 - graceful offline fallback
            emit(
                "run.fallback",
                agent="supervisor",
                title="Deep agent unavailable; switching to the local storyteller.",
                payload={"error": str(error)[:400]},
            )
            return TemplatePlanner().plan(context, emit)

    def _describe_references(self, context: StorybookContext, emit: EventSink) -> str:
        emit("agent.started", agent="photo_analyst", title="Studying your photos")
        if not context.reference_images or not settings.gemini_api_key:
            note = (
                f"{len(context.reference_images)} reference photo(s) will anchor character "
                "consistency across every page."
            )
            emit("agent.thought", agent="photo_analyst", title=note)
            return note
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.gemini_api_key)
            contents: list[Any] = [
                (
                    "Describe the recurring people, pets, clothing, colors, and settings in "
                    "these photos so an illustrator can keep them consistent. Be concise."
                )
            ]
            for image in context.reference_images[:4]:
                contents.append(
                    types.Part.from_bytes(
                        data=image,
                        mime_type="image/png" if image[:8].startswith(b"\x89PNG") else "image/jpeg",
                    )
                )
            response = client.models.generate_content(
                model=settings.gemini_text_model, contents=contents
            )
            note = (response.text or "").strip() or "Photo notes unavailable."
        except Exception as error:  # noqa: BLE001
            note = f"Photo analysis skipped ({error})."
        emit(
            "agent.thought",
            agent="photo_analyst",
            title=note[:280],
            payload={"notes": note[:1200]},
        )
        return note

    async def _run_agent(
        self, context: StorybookContext, notes: str, emit: EventSink
    ) -> StorybookPlan:
        from deepagents import create_deep_agent
        from langchain.agents.middleware import TodoListMiddleware
        from langchain_google_genai import ChatGoogleGenerativeAI

        model = ChatGoogleGenerativeAI(
            model=settings.gemini_text_model,
            google_api_key=settings.gemini_api_key,
            temperature=0.8,
        )
        agent = create_deep_agent(
            model=model,
            system_prompt=(
                "You are Story Sprout, a warm children's storybook director. "
                "Use write_todos to plan. Delegate the narrative to the story_architect "
                "subagent and the visual direction to the art_director subagent. Then return "
                "a complete StorybookPlan. Each page needs 2-4 sentences of story text and a "
                "detailed illustration prompt. Keep exactly the requested number of pages."
            ),
            middleware=[TodoListMiddleware()],
            subagents=self.SUBAGENTS,
            response_format=StorybookPlan,
        )

        handler = _TraceHandler(emit)
        task = (
            f"Create a {context.page_count}-page storybook.\n"
            f"Title hint: {context.story_title}\n"
            f"Hero: {context.child}\n"
            f"Theme world: {context.theme}\n"
            f"Interview answers: {json.dumps(context.answers, ensure_ascii=False)}\n"
            f"Photo notes: {notes}\n"
            f"Return exactly {context.page_count} pages, numbered 1 through "
            f"{context.page_count}."
        )
        result = await agent.ainvoke(
            {"messages": [{"role": "user", "content": task}]},
            config={"callbacks": [handler], "recursion_limit": 80},
        )

        structured = result.get("structured_response")
        plan = _parse_plan(structured)
        if plan is None:
            messages = result.get("messages") or []
            if messages:
                plan = _parse_plan(_message_text(messages[-1]))
        if plan is None or not plan.pages:
            raise ValueError("Deep agent did not return a usable storybook plan")

        if not plan.title:
            plan.title = context.story_title
        return plan


class _TraceHandler:
    """Duck-typed async callback handler that maps agent activity to trace events."""

    def __new__(cls, emit: EventSink):
        from langchain_core.callbacks import AsyncCallbackHandler

        class Handler(AsyncCallbackHandler):
            def __init__(self) -> None:
                self.emit = emit

            async def on_chat_model_start(self, serialized, messages, **kwargs):
                self.emit(
                    "agent.started",
                    agent=_name(serialized, kwargs, "supervisor"),
                    title="Thinking about the next beat",
                )

            async def on_chat_model_end(self, response, **kwargs):
                message = getattr(response, "generations", None)
                text = ""
                if message:
                    try:
                        text = _message_text(message[0][0].message)
                    except Exception:  # noqa: BLE001
                        text = ""
                if text:
                    self.emit(
                        "agent.thought",
                        agent=_name(None, kwargs, "supervisor"),
                        title=text[:280],
                        payload={"text": text[:1200]},
                    )

            async def on_tool_start(self, serialized, input_str, **kwargs):
                self.emit(
                    "tool.started",
                    agent=_name(serialized, kwargs, "supervisor"),
                    title=f"Using {serialized.get('name', 'tool')}",
                    payload={"input": str(input_str)[:500]},
                )

            async def on_tool_end(self, output, **kwargs):
                self.emit(
                    "tool.finished",
                    agent=_name(None, kwargs, "supervisor"),
                    title="Tool finished",
                    payload={"output": str(output)[:500]},
                )

            async def on_chain_start(self, serialized, inputs, **kwargs):
                name = (serialized or {}).get("name")
                if name in {"story_architect", "art_director"}:
                    self.emit("agent.started", agent=name, title=f"{name} is working")

            def _noop(self, *args, **kwargs):
                return None

        return Handler()


def _name(serialized: Any, kwargs: dict[str, Any], default: str) -> str:
    if isinstance(serialized, dict):
        name = serialized.get("name")
        if name:
            return str(name)[:80]
    for key in ("name", "agent_name"):
        value = kwargs.get(key)
        if value:
            return str(value)[:80]
    return default


def build_planner() -> StorybookPlanner:
    if settings.storybook_use_deep_agent and settings.gemini_api_key:
        return DeepAgentPlanner()
    return TemplatePlanner()
