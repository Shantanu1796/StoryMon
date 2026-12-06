# Storybook Agent Implementation Plan

> **For agentic workers:** Use `superpowers:subagent-driven-development` or execute inline. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Generate and persist an illustrated storybook from a user's photos and interview answers, driven by a streaming multi-agent pipeline using Nano Banana.

**Architecture:** DB-backed job queue runs a `StorybookPipeline`. The pipeline gets a `StorybookPlan` from a `DeepAgentPlanner` (deepagents supervisor + subagents + `write_todos`) or a deterministic `TemplatePlanner` when no key is configured, then generates page images through an `ImageProvider` (Nano Banana or local Pillow) and persists pages/images/events.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, `deepagents` + `langchain-google-genai`, `google-genai`, Pillow, React/Vite.

**Spec:** `docs/superpowers/specs/2026-12-05-storybook-agent-design.md`

## Global Constraints

- Python 3.11+; existing deps. New: `deepagents>=0.7`, `langchain-google-genai`, `google-genai`.
- Never commit `GEMINI_API_KEY`.
- All routes ownership-checked; media via signed JWT tokens.
- Tests must not hit the network (`STORYBOOK_WORKER_ENABLED=false`, local providers).
- 8 pages + cover default (`STORYBOOK_MAX_PAGES=8`).

---

## Task 1: Models, config, migration

**Files:** create `app/models/storybook.py`, `app/schemas/storybook.py`,
`app/storage/storybooks.py`; modify `app/core/config.py`, `app/models/__init__.py`,
`migrations/versions/0004_storybooks.py`.

- [ ] Add config fields.
- [ ] Add `Storybook`, `StorybookPage`, `StorybookEvent`.
- [ ] Add migration `0004_storybooks`.
- [ ] Add `StorybookStorage`.
- [ ] Add Pydantic schemas.
- [ ] Test: create tables + round-trip.
- [ ] Commit.

## Task 2: Providers

**Files:** create `app/services/storybook_providers.py`.

- [ ] `ImageGenerationError`, `ImageProvider` protocol.
- [ ] `NanoBananaImageProvider` (google-genai, reference images, parse parts).
- [ ] `LocalImageProvider` (Pillow gradients).
- [ ] `build_image_provider()`.
- [ ] Test: local provider returns image bytes; nano-banana parses a fake response.

## Task 3: Planning + pipeline

**Files:** create `app/services/storybook_planner.py`,
`app/services/storybook_pipeline.py`.

- [ ] `StorybookPlan` / `PagePlan` models.
- [ ] `StorybookContext`, `EventEmitter` (DB sequence).
- [ ] `TemplatePlanner` deterministic 8-page plan.
- [ ] `DeepAgentPlanner` (`create_deep_agent`, subagents, streaming -> events).
- [ ] `StorybookPipeline` persists text, generates images, retries, emits.
- [ ] Test: pipeline with local planner/provider writes pages + events.

## Task 4: Job runner + worker

**Files:** create `app/services/storybook_jobs.py`; modify `app/main.py`.

- [ ] `enqueue_storybook`, `run_storybook`, `run_next_storybook`.
- [ ] Worker thread start/stop in lifespan (disabled in tests).
- [ ] Stale job reclaim.
- [ ] Test: enqueue -> run_next -> completed; failure marks failed.

## Task 5: API + SSE + signed tokens

**Files:** create `app/api/routes/storybooks.py`; modify `app/api/router.py`,
`app/api/routes/stories.py`, `app/services/media.py`.

- [ ] Add `create_storybook_token` / `decode_storybook_token`.
- [ ] POST `/stories/{id}/storybook`.
- [ ] GET list/detail/retry/image/events.
- [ ] SSE replay by `seq`.
- [ ] Tests: ownership, enqueue, image token, SSE events, retry.

## Task 6: Frontend

**Files:** create `frontend/src/api/storybooks.js`, `frontend/src/pages/StorybookStudio.jsx`,
`frontend/src/pages/StorybookReader.jsx`, `frontend/src/hooks/useStorybookEvents.js`;
modify `CreateStory.jsx`, `App.jsx`, `Library.jsx`, `data.js`, `styles.css`.

- [ ] API client + SSE hook.
- [ ] Studio page: trace, plan, page thumbnails, progress.
- [ ] Reader page.
- [ ] Wire creation -> studio -> reader; library links.
- [ ] Build + lint.

## Task 7: Verify

- [ ] `pytest`
- [ ] `ruff check .`
- [ ] `npm run build`
- [ ] End-to-end smoke with local provider.
