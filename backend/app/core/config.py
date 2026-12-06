from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "StoryMon API"
    api_prefix: str = "/api/v1"
    database_url: str = (
        "postgresql+psycopg://storymon:storymon_dev_password@localhost:5432/storymon"
    )
    jwt_secret: str = "local-development-secret-change-before-deploying"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440
    frontend_origin: str = "http://localhost:5173"
    seed_demo_user: bool = True
    demo_user_name: str = "Shantanu Seth"
    demo_user_email: str = "shantanu.seth@coditation.com"
    demo_user_password: str = "Bloodhound@12345"
    photo_storage_dir: str = "./.data/photos"
    max_photos_per_user: int = 500
    max_photo_bytes: int = 10_000_000
    media_url_expire_minutes: int = 1440
    frontend_base_url: str = "http://localhost:5173"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_from_name: str = "StoryMon"
    family_invite_expire_days: int = 7

    gemini_api_key: str = ""
    gemini_text_model: str = "gemini-2.5-flash"
    nano_banana_model: str = "gemini-2.5-flash-image"
    storybook_provider: str = "auto"
    storybook_use_deep_agent: bool = True
    storybook_storage_dir: str = "./.data/storybooks"
    storybook_max_pages: int = 8
    storybook_max_image_retries: int = 2
    storybook_worker_enabled: bool = True
    storybook_worker_poll_seconds: float = 1.0
    storybook_job_timeout_seconds: int = 900
    storybook_event_url_expire_minutes: int = 1440

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

