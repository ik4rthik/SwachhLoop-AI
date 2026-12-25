"""Connection settings and migrations."""

from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from pydantic import ValidationError
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from backend.core.config import Settings
from backend.db import init_db
from backend.db.init_db import FIRST_REVISION, migrate_database
from backend.db.session import Base, engine_options
from tests.conftest import TEST_POSTGRES_URL

SESSION_POOLER = "postgresql://postgres.ref:p%40ss@aws-0-ap-south-1.pooler.supabase.com:5432/postgres"


def make_settings(**values) -> Settings:
    return Settings(_env_file=None, app_env="test", secret_key="k" * 40, **values)


# --- Settings ---------------------------------------------------------------

@pytest.mark.parametrize("prefix", ["postgres://", "postgresql://", "postgresql+asyncpg://"])
def test_supabase_connection_string_works_as_copied(prefix):
    config = make_settings(database_url=SESSION_POOLER.replace("postgresql://", prefix) + " ")
    options = engine_options(config.database_url)
    assert options["url"].drivername == "postgresql+asyncpg"
    assert options["url"].password == "p@ss"
    assert options["connect_args"]["ssl"] == "require"
    assert options["pool_size"] + options["max_overflow"] <= 7


def test_sslmode_is_translated_for_the_driver():
    options = engine_options("postgresql+asyncpg://u:p@db.example.com/x?sslmode=verify-full")
    assert options["connect_args"]["ssl"] == "verify-full"
    assert "sslmode" not in options["url"].query
    assert "ssl" not in engine_options("postgresql+asyncpg://u:p@localhost/x")["connect_args"]


@pytest.mark.parametrize("values,message", [
    ({"database_url": SESSION_POOLER.replace(":5432", ":6543")}, "Session pooler"),
    ({"database_url": "postgresql://postgres:[YOUR-PASSWORD]@host:port/postgres"}, "not a valid"),
    (
        {"database_url": "postgresql://postgres:[YOUR-DATABASE-PASSWORD]@host:5432/postgres"},
        "square brackets",
    ),
    ({"storage_backend": "s3"}, "storage_backend"),
    ({"storage_backend": "supabase"}, "SUPABASE_URL"),
    ({"storage_backend": "supabase", "supabase_url": "https://x.supabase.co",
      "supabase_secret_key": "sb_publishable_x"}, "publishable key"),
])
def test_wrong_settings_are_explained(values, message):
    with pytest.raises(ValidationError, match=message):
        make_settings(**values)


def test_setting_errors_do_not_reveal_secrets():
    with pytest.raises(ValidationError) as caught:
        make_settings(bootstrap_admin_password="hunter2", supabase_secret_key="sb_secret_private")
    assert "hunter2" not in str(caught.value) and "sb_secret_private" not in str(caught.value)


# --- Migrations -------------------------------------------------------------

@pytest.fixture
async def empty_engine(tmp_path):
    if TEST_POSTGRES_URL:
        engine = create_async_engine(TEST_POSTGRES_URL, poolclass=NullPool)
    else:
        engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'm.db'}", poolclass=NullPool)

    async def wipe():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.execute(text("DROP TABLE IF EXISTS alembic_version"))

    await wipe()
    yield engine
    await wipe()
    await engine.dispose()


async def differences_from_models(engine) -> list:
    async with engine.connect() as conn:
        return await conn.run_sync(
            lambda c: compare_metadata(MigrationContext.configure(c), Base.metadata)
        )


def upgrade_to(connection, revision: str) -> None:
    config = Config()
    config.set_main_option("script_location", str(Path(init_db.__file__).parent / "migrations"))
    config.attributes["connection"] = connection
    command.upgrade(config, revision)


async def test_reports_from_before_deadlines_existed(empty_engine):
    async with empty_engine.begin() as conn:
        await conn.run_sync(upgrade_to, "0001")
        await conn.execute(text(
            "INSERT INTO users (id, email, hashed_password, full_name, role, is_active) "
            "VALUES (1, 'c@example.com', 'x', 'C', 'CITIZEN', true)"
        ))
        for number, state in ((1, "RESOLVED"), (2, "CLEANING")):
            await conn.execute(text(
                "INSERT INTO complaints (id, citizen_id, status, priority, updated_at) "
                f"VALUES ({number}, 1, '{state}', 'LOW', '2026-12-20 10:00:00')"
            ))
    await migrate_database(empty_engine)
    async with empty_engine.connect() as conn:
        rows = (await conn.execute(text(
            "SELECT due_at, resolved_at = updated_at, missed_deadlines, reopened_count FROM complaints ORDER BY id"
        ))).all()
    # Nothing is suddenly overdue, and finished reports can still be rechecked
    assert [(due, bool(same), missed, again) for due, same, missed, again in rows] == [
        (None, True, 0, 0), (None, False, 0, 0)
    ]


async def test_migrations_build_exactly_the_models(empty_engine):
    await migrate_database(empty_engine)
    assert await differences_from_models(empty_engine) == []


async def test_database_from_before_migrations_keeps_its_data(empty_engine):
    async with empty_engine.begin() as conn:
        await conn.run_sync(upgrade_to, FIRST_REVISION)
        await conn.execute(text("DROP TABLE alembic_version"))
        await conn.execute(Base.metadata.tables["users"].insert().values(
            email="old@example.com", hashed_password="x", full_name="Old User", role="CITIZEN",
        ))
    await migrate_database(empty_engine)
    await migrate_database(empty_engine)  # every later start
    async with empty_engine.connect() as conn:
        assert await conn.scalar(text("SELECT email FROM users")) == "old@example.com"
        assert await conn.scalar(text("SELECT count(*) FROM alembic_version")) == 1


@pytest.mark.skipif(not TEST_POSTGRES_URL, reason="needs PostgreSQL")
async def test_supabase_web_api_roles_cannot_reach_any_table(empty_engine):
    async with empty_engine.begin() as conn:
        for role in ("anon", "authenticated"):
            if not await conn.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :r"), {"r": role}):
                await conn.execute(text(f"CREATE ROLE {role}"))
            # Supabase projects grant new tables to these roles by default
            await conn.execute(text(f"ALTER DEFAULT PRIVILEGES GRANT ALL ON TABLES TO {role}"))
            await conn.execute(text(f"ALTER DEFAULT PRIVILEGES GRANT ALL ON SEQUENCES TO {role}"))
    try:
        await migrate_database(empty_engine)
        async with empty_engine.connect() as conn:
            tables = await conn.run_sync(lambda c: inspect(c).get_table_names())
            assert {"users", "complaints", "alembic_version"} <= set(tables)
            for table in tables:
                assert await conn.scalar(
                    text("SELECT relrowsecurity FROM pg_class WHERE oid = CAST(:t AS regclass)"), {"t": table}
                ), table
                for role in ("anon", "authenticated"):
                    for right in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE"):
                        allowed = await conn.scalar(
                            text("SELECT has_table_privilege(:r, :t, :p)"), {"r": role, "t": table, "p": right}
                        )
                        assert allowed is False, (role, table, right)
            assert not await conn.scalar(text("SELECT has_sequence_privilege('anon', 'users_id_seq', 'USAGE')"))
    finally:
        async with empty_engine.begin() as conn:
            for role in ("anon", "authenticated"):
                await conn.execute(text(f"ALTER DEFAULT PRIVILEGES REVOKE ALL ON TABLES FROM {role}"))
                await conn.execute(text(f"ALTER DEFAULT PRIVILEGES REVOKE ALL ON SEQUENCES FROM {role}"))
