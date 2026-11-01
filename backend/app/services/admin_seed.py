"""Create (or refresh) the admin account at startup.

There is deliberately no API for becoming an admin: citizens register through /auth/register
and always get role "citizen". The only way to get an admin is for the server operator to
set ADMIN_EMAIL / ADMIN_PASSWORD.

In development ONLY, if they are unset, a well-known demo admin is created so the demo works
out of the box. Never run production like that: set real credentials (any non-development
APP_ENV skips the demo account).
"""

from sqlalchemy import select

from app.core.config import settings
from app.core.logging import logger
from app.core.security import hash_password, verify_password
from app.db.session import AsyncSessionLocal
from app.models.user import User

DEV_ADMIN_EMAIL = "admin@formsathi.in"
DEV_ADMIN_PASSWORD = "Admin@123"


async def ensure_admin() -> None:
    email, password = settings.admin_email.strip(), settings.admin_password
    if not email or not password:
        if settings.app_env != "development":
            return
        email, password = DEV_ADMIN_EMAIL, DEV_ADMIN_PASSWORD
        logger.warning(
            "Using the DEMO admin account %s (development only). "
            "Set ADMIN_EMAIL and ADMIN_PASSWORD to change it.",
            email,
        )

    async with AsyncSessionLocal() as db:
        user = await db.scalar(select(User).where(User.email == email))
        if user is None:
            db.add(
                User(
                    name=settings.admin_name,
                    email=email,
                    hashed_password=hash_password(password),
                    role="admin",
                )
            )
            logger.info("Created admin account %s", email)
        else:
            user.role = "admin"
            if not verify_password(password, user.hashed_password):
                user.hashed_password = hash_password(password)  # keep it in step with the config
        await db.commit()
