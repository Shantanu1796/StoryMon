import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SEED_DEMO_USER"] = "false"
os.environ["SMTP_USER"] = "test@example.com"
os.environ["SMTP_PASSWORD"] = "test-password"
os.environ["SMTP_FROM_EMAIL"] = "test@example.com"
os.environ["FRONTEND_BASE_URL"] = "https://storymon.test"
os.environ["STORYBOOK_WORKER_ENABLED"] = "false"
os.environ["STORYBOOK_PROVIDER"] = "local"
os.environ["STORYBOOK_USE_DEEP_AGENT"] = "false"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services.email import get_email_sender
from app.storage.photos import LocalPhotoStorage, get_photo_storage
from app.storage.storybooks import StorybookStorage, get_storybook_storage


class FakeEmailSender:
    def __init__(self) -> None:
        self.messages: list[dict[str, str]] = []

    def send(self, to: str, subject: str, text: str, html: str) -> None:
        self.messages.append({"to": to, "subject": subject, "text": text, "html": html})


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with Session() as session:
        yield session
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def fake_email() -> FakeEmailSender:
    return FakeEmailSender()


@pytest.fixture()
def photo_storage(tmp_path):
    return LocalPhotoStorage(str(tmp_path))


@pytest.fixture()
def storybook_storage(tmp_path):
    return StorybookStorage(str(tmp_path / "storybooks"))


@pytest.fixture()
def client(db_session, fake_email, photo_storage, storybook_storage):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_email_sender] = lambda: fake_email
    app.dependency_overrides[get_photo_storage] = lambda: photo_storage
    app.dependency_overrides[get_storybook_storage] = lambda: storybook_storage
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
