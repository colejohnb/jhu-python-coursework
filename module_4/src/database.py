"""Share DATABASE_URL configuration between SQLAlchemy and psycopg."""

import os

import psycopg
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker


def database_url(value=None):
    """Resolve an explicit override or DATABASE_URL; require PostgreSQL."""
    value = value if value is not None else os.environ.get("DATABASE_URL")
    if not value:
        raise ValueError("Set DATABASE_URL to the PostgreSQL database URL.")
    url = make_url(value)
    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise ValueError("DATABASE_URL must use postgresql or postgresql+psycopg.")
    return url


def create_session_factory(url=None):
    """Create a session factory without opening a database connection."""
    engine = create_engine(database_url(url).set(drivername="postgresql+psycopg"))
    return sessionmaker(bind=engine, expire_on_commit=False)


def get_connection(url=None):
    """Open psycopg using the same URL, credentials, and options as the ORM."""
    connection_url = database_url(url).set(drivername="postgresql")
    return psycopg.connect(connection_url.render_as_string(hide_password=False))
