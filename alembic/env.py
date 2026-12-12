"""Alembic environment — the zcrapers schema source of truth.

URL resolution (in priority order):
  1) `alembic -x db_url=...`
  2) `sqlalchemy.url` in alembic.ini (when set)
  3) ZCRAPERS_DATABASE_URL / app.config.get_settings().database_url

Two run modes:
  * plain CLI       -> the sync engine is created here.
  * called by app   -> the caller injects `config.attributes["connection"]`
                       (see app/db.py:init_db) so the migration uses the
                       connection that already exists (avoids lock/reconnect).
"""
from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlalchemy.engine import Connection

from app.config import get_settings
from app.models import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _sync_url(url: str) -> str:
    """Turn an async URL into the sync driver URL that Alembic uses."""
    return (
        url.replace("+aiosqlite", "")
        .replace("+asyncpg", "+psycopg")  # needs `psycopg` (v3) when moving to PG
    )


def resolve_url() -> str:
    x = context.get_x_argument(as_dictionary=True)
    if x.get("db_url"):
        return _sync_url(x["db_url"])
    ini_url = (config.get_main_option("sqlalchemy.url") or "").strip()
    if ini_url:
        return _sync_url(ini_url)
    return _sync_url(get_settings().database_url)


def run_migrations_offline() -> None:
    context.configure(
        url=resolve_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = config.attributes.get("connection", None)
    if connectable is not None:
        # Connection injected by the app: do not open/commit our own engine.
        do_run_migrations(connectable)
        return

    section = config.get_section(config.config_ini_section, {}) or {}
    section["sqlalchemy.url"] = resolve_url()
    engine = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with engine.connect() as connection:
        do_run_migrations(connection)
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
