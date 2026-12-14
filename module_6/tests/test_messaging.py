"""Task topology, envelope, transaction routing, acknowledgements and reconnects."""
import json
import runpy
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pika
import pytest
import consumer
import publisher
import load_data
import database

pytestmark = pytest.mark.integration


@pytest.fixture
def broker(monkeypatch):
    monkeypatch.setenv('RABBITMQ_URL', 'amqp://user:synthetic@rabbitmq:5672/%2F')
    connection = MagicMock()
    channel = connection.channel.return_value
    monkeypatch.setattr(pika, 'BlockingConnection', Mock(return_value=connection))
    return connection, channel


def test_publish_envelope_and_topology(broker):
    connection, channel = broker
    publisher.publish_task('scrape_new_data', {'max_pages': 3, 'delay': 5}, {'test': True})
    channel.exchange_declare.assert_called_once_with(exchange='tasks', exchange_type='direct', durable=True)
    channel.queue_declare.assert_called_once_with(queue='tasks_q', durable=True)
    channel.queue_bind.assert_called_once_with(exchange='tasks', queue='tasks_q', routing_key='tasks')
    call = channel.basic_publish.call_args.kwargs
    envelope = json.loads(call['body'])
    assert envelope['kind'] == 'scrape_new_data'
    assert envelope['payload'] == {'max_pages': 3, 'delay': 5}
    assert datetime.fromisoformat(envelope['ts']).utcoffset().total_seconds() == 0
    assert b' ' not in call['body']
    assert call['properties'].delivery_mode == 2 and call['properties'].headers == {'test': True}
    assert call['exchange'] == 'tasks' and call['routing_key'] == 'tasks'
    connection.close.assert_called_once()


def test_publish_defaults_and_errors(broker, monkeypatch):
    connection, channel = broker
    publisher.publish_task('recompute_analytics')
    assert json.loads(channel.basic_publish.call_args.kwargs['body'])['payload'] == {}
    with pytest.raises(ValueError):
        publisher.publish_task('unknown')
    channel.basic_publish.side_effect = pika.exceptions.NackError([])
    with pytest.raises(publisher.PublishError):
        publisher.publish_task('recompute_analytics')
    channel.basic_publish.side_effect = None
    channel.queue_declare.side_effect = OSError('declare failed')
    with pytest.raises(publisher.PublishError):
        publisher._open_channel()
    channel.queue_declare.side_effect = None
    monkeypatch.delenv('RABBITMQ_URL')
    with pytest.raises(publisher.PublishError):
        publisher._open_channel()


@pytest.mark.parametrize('value', [[], {}, {'kind': 'unknown'},
    {'kind': 'scrape_new_data', 'ts': '2026-10-10'},
    {'kind': 'scrape_new_data', 'ts': 'bad'},
    {'kind': 'scrape_new_data', 'ts': '2026-10-10T00:00:00+00:00', 'payload': []},
    *[{'kind': 'scrape_new_data', 'ts': '2026-10-10T00:00:00+00:00', 'payload': p}
      for p in ({'max_pages': True}, {'max_pages': 0}, {'delay': -1}, {'delay': True},
                {'delay': float('inf')}, {'unknown': 1})],
    {'kind': 'recompute_analytics', 'ts': '2026-10-10T00:00:00+00:00', 'payload': {'bad': 1}},
])
def test_invalid_messages_are_nacked(value):
    channel = Mock()
    consumer.handle_message(channel, SimpleNamespace(delivery_tag=1), None, json.dumps(value).encode())
    channel.basic_nack.assert_called_once_with(delivery_tag=1, requeue=False)
    channel.basic_ack.assert_not_called()


def test_malformed_and_valid_defaults():
    for body in [b'not json', b'\xff', b'{"kind":"scrape_new_data"}']:
        channel = Mock()
        consumer.handle_message(channel, SimpleNamespace(delivery_tag=1), None, body)
        channel.basic_nack.assert_called_once()
    task = consumer.validate_task(b'{"kind":"scrape_new_data","ts":"2026-10-10T00:00:00+00:00"}')
    assert task['payload'] == {'max_pages': 3, 'delay': 5}
    channel = Mock()
    consumer.handle_message(channel, SimpleNamespace(delivery_tag=2), None,
                            b'{"kind":"recompute_analytics","ts":"2026-10-10T00:00:00+00:00","payload":{}}',
                            processor=Mock())
    channel.basic_ack.assert_called_once_with(delivery_tag=2)


def test_recompute_commits_and_uses_summary(db_url, records, monkeypatch):
    load_data.insert_records(records)
    monkeypatch.setattr(consumer, 'get_connection', database.get_connection)
    consumer.process_task({'kind': 'recompute_analytics', 'payload': {}})
    with database.get_connection() as connection:
        result = connection.execute('SELECT results FROM analytics_summary').fetchone()[0]
    assert result['q1'] == 3 and len(result) == 11
    consumer.process_task({'kind': 'recompute_analytics', 'payload': {}})
    with database.get_connection() as connection:
        assert connection.execute('SELECT count(*) FROM analytics_summary').fetchone() == (1,)


def test_recompute_handler_rejects_payload():
    connection = Mock()
    with pytest.raises(ValueError):
        consumer.handle_recompute_analytics(connection, {'unexpected': 1})
    connection.execute.assert_not_called()


def test_consumer_waits_and_closes(broker):
    connection, channel = broker
    channel.start_consuming.side_effect = KeyboardInterrupt
    consumer.main()
    channel.basic_qos.assert_called_once_with(prefetch_count=1)
    assert channel.basic_consume.call_args.kwargs['auto_ack'] is False
    connection.close.assert_called_once()


def test_consumer_reconnects(broker, monkeypatch):
    connection, channel = broker
    monkeypatch.setattr(pika, 'BlockingConnection', Mock(side_effect=[OSError('lost'), connection]))
    pause = Mock()
    monkeypatch.setattr(consumer.time, 'sleep', pause)
    channel.start_consuming.side_effect = KeyboardInterrupt
    consumer.main()
    pause.assert_called_once_with(3)


def test_readiness_and_cli(broker, monkeypatch):
    connection, _ = broker
    monkeypatch.setattr(consumer, 'get_connection', MagicMock())
    connection.__enter__.return_value = connection
    connection.channel.return_value.queue_declare.return_value.method.consumer_count = 1
    consumer.ready()
    connection.channel.return_value.queue_declare.return_value.method.consumer_count = 0
    with pytest.raises(RuntimeError):
        consumer.ready()
    connection.channel.return_value.queue_declare.return_value.method.consumer_count = 1
    monkeypatch.setattr('sys.argv', ['consumer.py', '--healthcheck'])
    # CLI uses the module's real imports, with DB connection replaced safely.
    monkeypatch.setattr(database, 'get_connection', MagicMock())
    runpy.run_path(str(Path(consumer.__file__)), run_name='__main__')
    monkeypatch.setattr('sys.argv', ['consumer.py'])
    connection.channel.return_value.start_consuming.side_effect = KeyboardInterrupt
    runpy.run_path(str(Path(consumer.__file__)), run_name='__main__')


@pytest.mark.parametrize("pages", [True, 0, 101, "17", 1.5])
def test_invalid_page_count(pages):
    payload = {"max_pages": pages}
    with pytest.raises(ValueError):
        publisher.publish_task("scrape_new_data", payload)
    with pytest.raises(ValueError):
        consumer.validate_task(json.dumps({"kind": "scrape_new_data",
            "ts": "2026-10-10T00:00:00+00:00", "payload": payload}).encode())
