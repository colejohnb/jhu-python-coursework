"""Publish the assignment's persistent task envelope to its durable topology."""

from contextlib import suppress
from datetime import datetime, timezone
import json
import os

import pika

EXCHANGE = "tasks"
QUEUE = "tasks_q"
ROUTING_KEY = "tasks"


class PublishError(RuntimeError):
    """RabbitMQ did not confirm task acceptance."""


def _open_channel():
    """Return a connection/channel pair with idempotent durable declarations."""
    connection = None
    try:
        parameters = pika.URLParameters(os.environ["RABBITMQ_URL"])
        parameters.connection_attempts = 1
        parameters.socket_timeout = 5
        parameters.stack_timeout = 10
        parameters.blocked_connection_timeout = 5
        connection = pika.BlockingConnection(parameters)
        channel = connection.channel()
        channel.exchange_declare(exchange=EXCHANGE, exchange_type="direct", durable=True)
        channel.queue_declare(queue=QUEUE, durable=True)
        channel.queue_bind(exchange=EXCHANGE, queue=QUEUE, routing_key=ROUTING_KEY)
        channel.confirm_delivery()
        return connection, channel
    except (pika.exceptions.AMQPError, OSError, ValueError, KeyError) as error:
        if connection is not None and connection.is_open:
            with suppress(pika.exceptions.AMQPError, OSError):
                connection.close()
        raise PublishError("Unable to open RabbitMQ channel.") from error


def publish_task(kind: str, payload: dict | None = None,
                 headers: dict | None = None) -> None:
    """Publish compact JSON, confirm acceptance, and always close the connection."""
    if kind not in {"scrape_new_data", "recompute_analytics"}:
        raise ValueError("Unsupported task kind.")
    if kind == "scrape_new_data":
        pages = (payload or {}).get("max_pages", 3)
        if isinstance(pages, bool) or not isinstance(pages, int) or not 1 <= pages <= 100:
            raise ValueError("Invalid page count.")
    body = json.dumps({"kind": kind, "ts": datetime.now(timezone.utc).isoformat(),
                       "payload": payload or {}}, separators=(",", ":")).encode("utf-8")
    connection, channel = _open_channel()
    try:
        channel.basic_publish(
            exchange=EXCHANGE, routing_key=ROUTING_KEY, body=body, mandatory=True,
            properties=pika.BasicProperties(delivery_mode=2, headers=headers or {},
                                            content_type="application/json"),
        )
    except (pika.exceptions.AMQPError, OSError) as error:
        raise PublishError("Unable to publish task.") from error
    finally:
        if connection.is_open:
            with suppress(pika.exceptions.AMQPError, OSError):
                connection.close()
