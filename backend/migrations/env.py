"""Alembic migration environment.

The target metadata is the application's :class:`~app.db.base.Base`, and the database URL is
taken from application settings so the same migrations run against SQLite (dev/tests) and
PostgreSQL (primary target). ``MoneyType`` gets a custom renderer so migrations stay portable:
on SQLite it becomes an integer number of minor units, on PostgreSQL ``NUMERIC(18, 2)``.
"""

from __future__ import annotations

from logging.config import fileConfig

import app.models  # noqa: F401  (registers every table on Base.metadata)
from alembic import context
from app.core.config import settings
from app.db.base import Base
from app.db.types import MoneyType
from sqlalchemy import engine_from_config, pool

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def render_item(type_, obj, autogen_context):  # noqa: ANN001, ANN201
    """Render custom column types by name so the generated migration imports them."""
    if type_ == "type" and isinstance(obj, MoneyType):
        autogen_context.imports.add("from app.db.types import MoneyType")
        return "MoneyType()"
    return False


def run_migrations_offline() -> None:
    """Run migrations without a DBAPI connection (emits SQL to stdout)."""
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_as_batch=settings.database_url.startswith("sqlite"),
        render_item=render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against a live connection."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=settings.database_url.startswith("sqlite"),
            render_item=render_item,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
