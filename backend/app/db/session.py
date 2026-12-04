from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from app.core.config import settings


class Base(DeclarativeBase):
    pass


# Pool sized for ~4 uvicorn worker processes against Postgres max_connections=100.
# Budget: (pool_size + max_overflow) * num_processes <= max_connections - headroom
# 20 per process * 4 processes = 80, leaving 20 for Postgres internals, Celery, and admin access.
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=15,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()