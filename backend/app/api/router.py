from fastapi import APIRouter

from app.api.routes import albums, auth, family, health, photos, stories, storybooks

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(stories.router, prefix="/stories", tags=["stories"])
api_router.include_router(storybooks.router, prefix="/storybooks", tags=["storybooks"])
api_router.include_router(photos.router, prefix="/photos", tags=["photos"])
api_router.include_router(albums.router, prefix="/albums", tags=["albums"])
api_router.include_router(family.router, prefix="/family", tags=["family"])

