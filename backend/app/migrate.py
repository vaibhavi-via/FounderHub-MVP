from pathlib import Path

from sqlalchemy import create_engine, text

from .core.config import settings
from .db import engine

BASE_DIR = Path(__file__).resolve().parents[1]
MIGRATIONS_DIR = BASE_DIR / "migrations"
MIGRATION_DATABASE_URL = settings.database_url_unpooled.strip()
MIGRATION_ENGINE = (
    create_engine(MIGRATION_DATABASE_URL, pool_pre_ping=True)
    if MIGRATION_DATABASE_URL
    else engine
)


def migrate() -> None:
    with MIGRATION_ENGINE.begin() as connection:
        connection.exec_driver_sql(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version VARCHAR(255) PRIMARY KEY,
                applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.exec_driver_sql((BASE_DIR / "schema.sql").read_text(encoding="utf-8"))

    migration_files = sorted(MIGRATIONS_DIR.glob("[0-9][0-9][0-9]_*.sql"))
    for migration_file in migration_files:
        version = migration_file.stem
        with MIGRATION_ENGINE.begin() as connection:
            already_applied = connection.execute(
                text("SELECT 1 FROM schema_migrations WHERE version = :version"),
                {"version": version},
            ).first()
            if already_applied:
                continue
            connection.exec_driver_sql(migration_file.read_text(encoding="utf-8"))
            connection.execute(
                text("INSERT INTO schema_migrations (version) VALUES (:version)"),
                {"version": version},
            )
        print(f"Applied migration {version}.")


if __name__ == "__main__":
    try:
        migrate()
        print("Database migrations are up to date.")
    finally:
        if MIGRATION_ENGINE is not engine:
            MIGRATION_ENGINE.dispose()
