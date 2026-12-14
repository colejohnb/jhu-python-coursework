"""Consume Pull Data tasks and acknowledge only completed database loads."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
import json
import logging
import math
import os
from pathlib import Path
from datetime import datetime
import sys
import time

import pika
from psycopg.types.json import Jsonb

from scrape import refresh_pages
from database import get_connection
import query_data

# Compose mounts the instructor's db component beside the worker modules.
DB_DIRECTORY = Path(__file__).resolve().parent / "db"
if not DB_DIRECTORY.is_dir():
    DB_DIRECTORY = Path(__file__).resolve().parent.parent / "db"
sys.path.insert(0, str(DB_DIRECTORY))
from load_data import read_watermark, insert_incremental  # pylint: disable=wrong-import-position


EXCHANGE = "tasks"
QUEUE_NAME = "tasks_q"
ROUTING_KEY = "tasks"
LOGGER = logging.getLogger(__name__)


def connection_parameters():
    """Read broker configuration without opening a connection."""
    parameters = pika.URLParameters(os.environ["RABBITMQ_URL"])
    parameters.connection_attempts = 1
    parameters.socket_timeout = 5
    parameters.stack_timeout = 10
    parameters.blocked_connection_timeout = 5
    parameters.heartbeat = 60
    return parameters


def validate_task(body):
    """Validate the specified task envelope and bounded scraper parameters."""
    task = json.loads(body)
    if not isinstance(task, dict) or task.get("kind") not in TASK_HANDLERS:
        raise ValueError("Unsupported task kind.")
    timestamp = datetime.fromisoformat(task["ts"])
    if timestamp.tzinfo is None:
        raise ValueError("Task timestamp must include a timezone.")
    payload = task.get("payload", {})
    if not isinstance(payload, dict):
        raise ValueError("Payload must be an object.")
    if task["kind"] == "scrape_new_data":
        pages, delay = payload.get("max_pages", 3), payload.get("delay", 5)
        if isinstance(pages, bool) or not isinstance(pages, int) or not 1 <= pages <= 100:
            raise ValueError("max_pages must be an integer between 1 and 100.")
        if (isinstance(delay, bool) or not isinstance(delay, (int, float))
                or not 0 <= delay <= 60 or not math.isfinite(delay)):
            raise ValueError("delay must be a finite number between 0 and 60.")
        if set(payload) - {"max_pages", "delay"}:
            raise ValueError("Unknown scraper parameters.")
        payload = {"max_pages": pages, "delay": delay}
    elif payload:
        raise ValueError("Recompute payload must be empty.")
    return {"kind": task["kind"], "payload": payload}


def handle_scrape_new_data(conn, payload):
    """Read last-seen, scrape, and apply safe progress within the message transaction."""
    watermark = read_watermark(conn)
    records, reached = refresh_pages(
        max_pages=payload["max_pages"], delay=payload["delay"], interactive=False,
        last_seen_url=watermark,
    )
    inserted = insert_incremental(records, watermark, reached, conn)
    if not reached:
        LOGGER.warning("Old watermark not reached; retained it to avoid skipping results. "
                       "A larger max_pages may be needed.")
    LOGGER.info("Scrape completed: %s retrieved, %s inserted", len(records), inserted)


def handle_recompute_analytics(conn, payload):
    """Recompute and store the eleven UI-facing analyses atomically."""
    if payload:
        raise ValueError("Recompute payload must be empty.")
    results = {f"q{number}": getattr(query_data, f"question_{number}")(conn)
               for number in range(1, 12)}
    conn.execute("""
        INSERT INTO analytics_summary (singleton, results)
        VALUES (TRUE, %s)
        ON CONFLICT (singleton) DO UPDATE
        SET results = EXCLUDED.results, updated_at = now()
    """, (Jsonb(results, dumps=lambda value: json.dumps(value, default=float)),))
    LOGGER.info("Analytics recomputed")


TASK_HANDLERS = {"scrape_new_data": handle_scrape_new_data,
                 "recompute_analytics": handle_recompute_analytics}


def process_task(task):
    """Commit one DB transaction per task; rollback automatically on errors."""
    with get_connection() as conn:
        with conn.transaction():
            TASK_HANDLERS[task["kind"]](conn, task["payload"])


def handle_message(channel, method, _properties, body, processor=process_task):
    """Reject invalid/failed work; ack only after processing returns successfully."""
    try:
        task = validate_task(body)
    except (ValueError, UnicodeDecodeError, TypeError, KeyError, RecursionError):
        LOGGER.warning("Rejecting malformed or unsupported task")
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
        return
    LOGGER.info("Received %s task", task["kind"])
    # Browser work runs separately while the AMQP thread services heartbeats.
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(processor, task)
        while not future.done():
            channel.connection.sleep(0.2)
        try:
            future.result()
        except Exception:  # pylint: disable=broad-exception-caught
            LOGGER.exception("Task processing failed; rejecting without requeue")
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            return
    channel.basic_ack(delivery_tag=method.delivery_tag)
    LOGGER.info("Acknowledged %s task after commit", task["kind"])


def ready():
    """Check that initialization completed and this single-worker queue has a consumer."""
    with get_connection() as connection:
        connection.execute("SELECT 1 FROM applicants LIMIT 1")
        connection.execute("SELECT last_seen_url FROM scrape_watermark LIMIT 1")
    with pika.BlockingConnection(connection_parameters()) as connection:
        result = connection.channel().queue_declare(queue=QUEUE_NAME, passive=True)
        if result.method.consumer_count < 1:
            raise RuntimeError("Consumer is not ready.")


def main():
    """Wait continuously for deliveries and reconnect after transport failures."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("pika").setLevel(logging.WARNING)
    parameters = connection_parameters()
    while True:
        connection = None
        try:
            connection = pika.BlockingConnection(parameters)
            channel = connection.channel()
            channel.exchange_declare(exchange=EXCHANGE, exchange_type="direct", durable=True)
            channel.queue_declare(queue=QUEUE_NAME, durable=True)
            channel.queue_bind(exchange=EXCHANGE, queue=QUEUE_NAME, routing_key=ROUTING_KEY)
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(queue=QUEUE_NAME, on_message_callback=handle_message,
                                  auto_ack=False)
            LOGGER.info("Waiting for tasks on %s", QUEUE_NAME)
            channel.start_consuming()
        except KeyboardInterrupt:
            return
        except (pika.exceptions.AMQPError, OSError):
            LOGGER.warning("RabbitMQ connection interrupted; retrying in 3 seconds")
            time.sleep(3)
        finally:
            if connection is not None and connection.is_open:
                with suppress(pika.exceptions.AMQPError, OSError):
                    connection.close()


if __name__ == "__main__":
    if sys.argv[1:] == ["--healthcheck"]:
        ready()
    else:
        main()
