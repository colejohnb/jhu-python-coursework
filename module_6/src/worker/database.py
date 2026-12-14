"""Open worker PostgreSQL connections only when explicitly requested."""

import os

import psycopg


def get_connection(url=None):
    """Use DB_* settings or an explicit PostgreSQL connection-string override."""
    url = url if url is not None else os.environ.get("DATABASE_URL")
    if url is not None:
        return psycopg.connect(url)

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

    return psycopg.connect(
        host=values["DB_HOST"], port=port, dbname=values["DB_NAME"],
        user=values["DB_USER"], password=values["DB_PASSWORD"],
    )
