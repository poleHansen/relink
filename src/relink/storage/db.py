from __future__ import annotations

from sqlalchemy import create_engine as sqlalchemy_create_engine
from sqlalchemy.engine import Engine


def create_engine(database_url: str, **kwargs: object) -> Engine:
    """Create the shared SQLAlchemy engine for Relink storage."""
    options = {
        "pool_pre_ping": True,
        "future": True,
    }
    options.update(kwargs)
    return sqlalchemy_create_engine(database_url, **options)
