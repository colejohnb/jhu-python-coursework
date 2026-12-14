"""Build PostgreSQL configuration from DB_* variables or explicit test overrides."""

import os

import psycopg
from sqlalchemy import create_engine
from sqlalchemy.exc import ArgumentError
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import sessionmaker


def database_url(value=None):
    """Build a URL without interpolating secrets; explicit overrides bypass DB_*."""
    value = value if value is not None else os.environ.get("DATABASE_URL")
    if value is not None:
        try:
            url = make_url(value)
        except (ValueError, TypeError, ArgumentError):
            raise ValueError("Invalid DATABASE_URL override.") from None
        if url.drivername not in {"postgresql", "postgresql+psycopg"}:
            raise ValueError("DATABASE_URL must use postgresql or postgresql+psycopg.")
        return url

    names = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD")
    values = {name: os.environ.get(name) for name in names}
    missing = [name for name, value in values.items() if not value or not value.strip()]
    if missing:
        raise ValueError("Missing required database configuration: " + ", ".join(missing))
    try:
        port = int(values["DB_PORT"])
    except ValueError:
        raise ValueError("DB_PORT must be an integer between 1 and 65535.") from None
    if not 1 <= port <= 65535:
        raise ValueError("DB_PORT must be an integer between 1 and 65535.")
    return URL.create(
        "postgresql", username=values["DB_USER"], password=values["DB_PASSWORD"],
        host=values["DB_HOST"], port=port, database=values["DB_NAME"],
    )


def create_session_factory(url=None):
    """Create a session factory without opening a database connection."""
    engine = create_engine(database_url(url).set(drivername="postgresql+psycopg"),
                           pool_pre_ping=True)
    return sessionmaker(bind=engine, expire_on_commit=False)


def get_connection(url=None):
    """Open psycopg using the same URL, credentials, and options as the ORM."""
    connection_url = database_url(url).set(drivername="postgresql")
    return psycopg.connect(connection_url.render_as_string(hide_password=False))
