# Storybook Agent — Design

**Date:** 2026-12-05
**Status:** Approved

## Goal

Turn a family's selected photos and guided-interview answers into a saved,
illustrated storybook. A multi-stage AI agent plans the story, establishes a
consistent art style from the reference photos, and illustrates each page with
**Nano Banana** (Gemini native image generation). The agent's progress and
short rationales stream to the user as a reasoning trace.

## Non-goals (v1)

- PDF / print export.
- Cinematic video.
- Multi-provider routing (Gemini only; a local deterministic fallback exists for
  development and tests).

## Architecture

```text
POST /stories/{id}/storybook
   -> Storybook row (queued)
   -> DB-backed worker
        -> StorybookPipeline
             -> Planner (DeepAgentPlanner | TemplatePlanner)
             -> for each page: ImageProvider (NanoBanana | Local)
             -> persist pages + images, emit events
        -> Storybook row (completed | failed)
GET /storybooks/{id}/events  (SSE, signed token)  -> live reasoning trace
GET /storybooks/{id}                              -> saved book
GET /storybooks/{id}/pages/{n}/image              -> signed image
```

### Deep agent

- Supervisor built with `deepagents.create_deep_agent`.
- `TodoListMiddleware` gives `write_todos` planning.
- Subagents: `story_architect` (narrative beats) and `art_director`
  (style guide + per-page illustration prompts).
- Supervisor output is a structured `StorybookPlan` (`title`, `summary`,
  `style_guide`, `pages[]`).
- Streaming (`astream`, `stream_mode="updates"`, `subgraphs=True`) is mapped to
  typed trace events so the UI can show plan, subagent, and tool activity.
- If no `GEMINI_API_KEY` (or `STORYBOOK_USE_DEEP_AGENT=false`), a deterministic
  `TemplatePlanner` is used so the feature works offline.

### Reasoning trace

The trace is a structured event log, not raw hidden chain-of-thought:
`run.started`, `agent.thought`, `plan.updated`, `agent.started`,
`tool.started`, `tool.finished`, `page.generating`, `page.ready`,
`storybook.completed`, `run.failed`. Events carry a monotonic `seq` so the SSE
endpoint can replay after reconnect (`Last-Event-ID` / `?after=`).

### Image generation

- `NanoBananaImageProvider` uses `google-genai`: prompt + up to 3 reference
  images (the selected photos) per page, returning PNG/JPEG bytes.
- Retries with a repaired prompt (`MAX_IMAGE_RETRIES`), then fails the page.
- `LocalImageProvider` draws deterministic gradients via Pillow for dev/tests.
- Model IDs are configurable: `NANO_BANANA_MODEL`, `GEMINI_TEXT_MODEL`.

## Data model

- `storybooks`: id, story_id, owner_id, status, title, summary, style_guide,
  cover_page_number, page_count, provider, model, cost_estimate, error,
  created_at, updated_at.
- `storybook_pages`: id, storybook_id, page_number, text, prompt,
  image_storage_key, status, timestamps. Unique `(storybook_id, page_number)`.
- `storybook_events`: id, storybook_id, seq, type, agent, title, payload JSON,
  created_at. Index `(storybook_id, seq)`.

Images live under `STORYBOOK_STORAGE_DIR/{storybook_id}/page-{n}.png`.

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/api/v1/stories/{id}/storybook` | Enqueue generation |
| GET | `/api/v1/storybooks` | List my storybooks |
| GET | `/api/v1/storybooks/{id}` | Storybook + pages |
| GET | `/api/v1/storybooks/{id}/events?token=` | SSE trace (replayable) |
| GET | `/api/v1/storybooks/{id}/pages/{n}/image?token=` | Signed page image |
| POST | `/api/v1/storybooks/{id}/retry` | Requeue failed book |

All endpoints require auth; media/event tokens are scoped to the owning user and
the user's `token_version`.

## Worker

DB-backed queue with a daemon worker thread started in `lifespan`. Claims one
queued row at a time, marks `running`, runs the pipeline, then `completed` or
`failed`. A stale `running` row (older than `STORYBOOK_JOB_TIMEOUT_SECONDS`) is
reclaimed. Disabled in tests via `STORYBOOK_WORKER_ENABLED=false`.

## Frontend

- `StorybookStudio`: live trace panel (reuses `AgentOrb`/`thought-stream`),
  plan/todos, per-page thumbnails, progress.
- `StorybookReader`: saved book, cover + pages.
- `CreateStory` calls the new endpoint and routes to the studio.
- `api/storybooks.js` + SSE hook with reconnect/replay.
- Library links to saved storybooks.

## Security & privacy

- Photos are only sent to the image provider after the user triggers generation.
- All storybook/image/event access is ownership-checked and token scoped.
- `GEMINI_API_KEY` only from env; never committed.
- Cost guards: max pages, retry cap, optional per-user quota later.

## Testing

- pytest with the local planner/provider (no network): pipeline persistence,
  event sequencing, ownership, SSE replay, retry, worker claim.
- Deep-agent wiring is construction-tested; live generation is gated on a key.
- `ruff` + frontend build/lint.
