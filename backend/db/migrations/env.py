"""
SwachhLoop AI — Database Migrations
======================================
Runs automatically when the backend starts (see backend/db/init_db.py).

After changing a model, create the next migration, read it, and commit it:
    alembic revision --autogenerate --rev-id 0002 -m "what changed"
"""

import asyncio

from alembic import context
from sqlalchemy import Connection, inspect, text

import backend.models  # noqa: F401 — registers all tables with Base.metadata
from backend.db.session import Base, engine


def _block_supabase_web_api(connection: Connection) -> None:
    """
    Supabase can expose every table through a web API of its own. Only this
    backend may reach the data, so that API's roles lose their permissions, and
    row security without any policy denies them the rows as well. The backend
    owns the tables, so neither affects it.
    """
    ours = {*Base.metadata.tables, "alembic_version"}
    tables = sorted(ours.intersection(inspect(connection).get_table_names()))
    roles = connection.scalars(
        text("SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated')")
    ).all()
    for table in tables:
        connection.execute(text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
        for role in roles:
            connection.execute(text(f"REVOKE ALL ON TABLE {table} FROM {role}"))
            if table != "alembic_version":
                connection.execute(text(f"REVOKE ALL ON SEQUENCE {table}_id_seq FROM {role}"))


def run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        compare_type=True,
        render_as_batch=connection.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()
    if connection.dialect.name == "postgresql":
        _block_supabase_web_api(connection)


async def run_from_command_line() -> None:
    async with engine.begin() as connection:
        await connection.run_sync(run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported.")

provided_connection = context.config.attributes.get("connection")
if provided_connection is not None:
    run_migrations(provided_connection)
else:
    asyncio.run(run_from_command_line())
