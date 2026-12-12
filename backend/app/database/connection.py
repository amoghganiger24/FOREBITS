from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import BACKEND_DIR, settings


def _normalize_database_url(url: str) -> str:
    """Resolve relative SQLite paths against backend/ so every launch uses the same DB file."""
    if url.startswith("sqlite:///") and url != "sqlite:///:memory:":
        raw_path = url[len("sqlite:///"):]
        if not Path(raw_path).is_absolute():
            resolved = (BACKEND_DIR / raw_path).resolve()
            resolved.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{resolved.as_posix()}"
    return url


db_url = _normalize_database_url(settings.DATABASE_URL)
connect_args = {}
if db_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False, "timeout": 15}

engine = create_engine(
    db_url,
    connect_args=connect_args,
    pool_pre_ping=True,
)

# Enforce foreign keys and WAL concurrency in SQLite so writes commit reliably under polling
if db_url.startswith("sqlite"):
    is_memory_db = db_url == "sqlite:///:memory:"

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        if not is_memory_db:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

