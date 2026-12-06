from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User


def seed_demo_user() -> None:
    """Create the local demo account once when development seeding is enabled."""
    if not settings.seed_demo_user:
        return

    email = settings.demo_user_email.lower()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user:
            user.name = settings.demo_user_name
            user.password_hash = hash_password(settings.demo_user_password)
            user.email_verified = True
            db.commit()
            return
        db.add(
            User(
                name=settings.demo_user_name,
                email=email,
                password_hash=hash_password(settings.demo_user_password),
                email_verified=True,
            )
        )
        db.commit()

