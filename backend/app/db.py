from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from .config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI dependency: yields a session and always closes it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


BASELINE_REVISION = "0001"  # first Alembic migration == the old create_all() schema


def init_db() -> None:
    """Bring the database schema up to date with Alembic. Safe to call repeatedly.

    - fresh database: runs every migration from scratch
    - database created by the old create_all() (tables but no alembic_version):
      marked as the baseline revision first, then upgraded
    """
    import os
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect, text

    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

    cfg = Config(os.path.join(os.path.dirname(os.path.dirname(__file__)), "alembic.ini"))
    cfg.attributes["configure_logger"] = False  # keep uvicorn's logging config
    tables = set(inspect(engine).get_table_names())
    if "alembic_version" not in tables and "users" in tables:
        command.stamp(cfg, BASELINE_REVISION)
    command.upgrade(cfg, "head")
