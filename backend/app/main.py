from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.db.seed import seed_demo_user
from app.models import Story, User  # noqa: F401
from app.services.storybook_jobs import start_storybook_worker, stop_storybook_worker


@asynccontextmanager
async def lifespan(_: FastAPI):
    seed_demo_user()
    if settings.storybook_worker_enabled:
        start_storybook_worker()
    try:
        yield
    finally:
        stop_storybook_worker()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Authentication and family-story APIs for StoryMon.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_prefix)

