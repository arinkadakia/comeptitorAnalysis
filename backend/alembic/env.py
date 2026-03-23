"""
Alembic environment configuration.
Uses a sync engine (standard for Alembic migrations).
"""
import os
from logging.config import fileConfig
from dotenv import load_dotenv

# Load .env so DATABASE_URL is available without needing to set it manually
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

from sqlalchemy import engine_from_config, pool
from alembic import context

# ── Import all models so Alembic can detect them ──────────────────────────────
from app.database import Base
import app.models  # noqa: F401 — registers all models on Base.metadata

# ── Alembic config ─────────────────────────────────────────────────────────────
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# Read DATABASE_URL from environment and convert to sync psycopg2 URL for Alembic
database_url = os.environ.get("DATABASE_URL", "").replace(
    "postgresql+asyncpg://", "postgresql://"
)
if database_url:
    config.set_main_option("sqlalchemy.url", database_url)


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
