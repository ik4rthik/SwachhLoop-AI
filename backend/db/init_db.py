"""
SwachhLoop AI — Database Initialization
=========================================
Brings the tables up to date, then creates the first administrator and
(opt-in) demo users.

Usage:
    python -m backend.db.init_db

Also called automatically during FastAPI startup.

  SEED_DEMO_USERS=true            one demo account per role (local development)
  BOOTSTRAP_ADMIN_EMAIL/PASSWORD  the first real administrator
"""

import asyncio
import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, inspect, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from backend.core.config import settings
from backend.db.session import engine, AsyncSessionLocal
from backend.models import (  # noqa: F401  — registers all tables with Base.metadata
    User, UserRole, Complaint, CleaningTask, Notification, AuditLog
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Demo seed data (all share settings.demo_user_password)
# ---------------------------------------------------------------------------
DEMO_USERS = [
    {
        "email": "citizen@swachhloop.ai",
        "full_name": "Arjun Nair",
        "role": UserRole.CITIZEN,
        "phone": "+91 98765 43210",
        "ward": "Ward 7 — Kalady",
        "avatar_initials": "AN",
    },
    {
        "email": "cleaner@swachhloop.ai",
        "full_name": "Rajan Pillai",
        "role": UserRole.CLEANER,
        "phone": "+91 87654 32109",
        "ward": "Zone B — Kalady",
        "employee_id": "CLN-042",
        "avatar_initials": "RP",
    },
    {
        "email": "staff@swachhloop.ai",
        "full_name": "Priya Menon",
        "role": UserRole.MUNICIPAL_STAFF,
        "phone": "+91 76543 21098",
        "department": "Waste Management — Kalady Grama Panchayat",
        "employee_id": "STAFF-011",
        "avatar_initials": "PM",
    },
    {
        "email": "admin@swachhloop.ai",
        "full_name": "Dr. Suresh Kumar",
        "role": UserRole.ADMIN,
        "phone": "+91 65432 10987",
        "department": "IT & System Administration",
        "employee_id": "ADMIN-001",
        "avatar_initials": "SK",
    },
]
DEMO_USER_EMAILS = frozenset(u["email"] for u in DEMO_USERS)


# The tables as they were before migrations existed
FIRST_REVISION = "0001"
_MIGRATION_LOCK_ID = 7_305_118_042


def _migrate(connection: Connection) -> None:
    if connection.dialect.name == "postgresql":
        # During a deployment two servers can start together; the second one waits.
        connection.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": _MIGRATION_LOCK_ID})

    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    config.attributes["connection"] = connection

    tables = inspect(connection).get_table_names()
    if "users" in tables and "alembic_version" not in tables:
        command.stamp(config, FIRST_REVISION)
    command.upgrade(config, "head")


async def migrate_database(target: AsyncEngine = engine) -> None:
    """Create or update the tables. Existing data is kept."""
    async with target.begin() as connection:
        await connection.run_sync(_migrate)
    logger.info("Database tables are up to date.")


async def seed_demo_users(db: AsyncSession) -> None:
    """
    Insert demo users if they do not already exist.
    Existing demo accounts are moved to the configured DEMO_USER_PASSWORD.
    """
    # Import here to avoid circular imports at module level
    from backend.services.auth_service import hash_password, verify_password

    for user_data in DEMO_USERS:
        result = await db.execute(
            select(User).where(User.email == user_data["email"])
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            if not verify_password(settings.demo_user_password, existing.hashed_password):
                existing.hashed_password = hash_password(settings.demo_user_password)
            continue

        user = User(
            email=user_data["email"],
            hashed_password=hash_password(settings.demo_user_password),
            full_name=user_data["full_name"],
            role=user_data["role"],
            phone=user_data.get("phone"),
            ward=user_data.get("ward"),
            employee_id=user_data.get("employee_id"),
            department=user_data.get("department"),
            avatar_initials=user_data.get("avatar_initials"),
            is_active=True,
        )
        db.add(user)
        logger.info(f"Seeding demo user: {user_data['email']} ({user_data['role'].value})")

    await db.commit()
    logger.info("Demo user seeding complete.")


async def bootstrap_admin(db: AsyncSession) -> None:
    """Create the first administrator from the environment, if configured."""
    email, password = settings.bootstrap_admin_email, settings.bootstrap_admin_password
    if not email or not password:
        return

    from backend.repositories.user_repo import create_user, get_user_by_email
    from backend.services.auth_service import hash_password

    if await get_user_by_email(db, email) is not None:
        return
    await create_user(
        db=db,
        email=email,
        hashed_password=hash_password(password),
        full_name="Administrator",
        role=UserRole.ADMIN,
    )
    await db.commit()
    logger.info("Bootstrap administrator created.")


async def init_db() -> None:
    """Update the tables, then add the configured administrator and demo users."""
    await migrate_database()
    async with AsyncSessionLocal() as db:
        await bootstrap_admin(db)
        if settings.seed_demo_users:
            await seed_demo_users(db)
    logger.info("Database initialization complete.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(init_db())
