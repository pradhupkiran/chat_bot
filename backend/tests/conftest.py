import os
import sys
import uuid

import pytest

# make `import app...` work when running pytest from the backend/ dir or repo root
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


@pytest.fixture
def db():
    """A session on a fresh, throwaway Postgres database (dropped afterwards).

    Uses the server from DATABASE_URL (inside Docker: the `db` service). Tests that
    need it are skipped when no database is reachable.
    """
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url
    from sqlalchemy.orm import sessionmaker

    from app.config import settings
    from app.db import Base
    from app import models  # noqa: F401  (register tables)

    url = make_url(settings.database_url)
    name = f"test_{uuid.uuid4().hex[:10]}"
    try:
        admin = create_engine(url, isolation_level="AUTOCOMMIT")
        with admin.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{name}"'))
    except Exception as e:  # no database server here
        pytest.skip(f"no database available: {e.__class__.__name__}")

    engine = create_engine(url.set(database=name))
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()
