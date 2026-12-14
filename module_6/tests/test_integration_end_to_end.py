"""Controlled web-message-to-worker-to-PostgreSQL-to-UI flow."""
from unittest.mock import Mock
import pytest
import app
import consumer
import database
import load_data

pytestmark = pytest.mark.integration


def test_pull_recompute_and_render(db_url, sessions, records, monkeypatch):
    with database.get_connection() as connection:
        load_data.initialize_watermark(connection, [records[0]])
    monkeypatch.setattr(consumer, 'refresh_pages', Mock(return_value=(records[1:], True)))
    messages = []
    monkeypatch.setattr(app, 'publish_task', lambda kind, payload=None: messages.append(
        {'kind': kind, 'payload': payload or {}}))
    client = app.create_app({'DATABASE_URL': db_url, 'TESTING': True}, session_factory=sessions).test_client()
    assert client.post('/pull-data', data={'max_pages': '17'}).status_code == 202
    consumer.process_task(messages.pop())
    assert consumer.refresh_pages.call_args.kwargs["max_pages"] == 17
    assert client.post('/update-analysis').status_code == 202
    consumer.process_task(messages.pop())
    response = client.get('/analysis')
    assert response.status_code == 200 and response.data.count(b'Answer:') == 11
    with database.get_connection() as connection:
        assert connection.execute('SELECT count(*) FROM applicants').fetchone() == (3,)
        assert connection.execute('SELECT results FROM analytics_summary').fetchone() is not None
    assert client.post('/pull-data').status_code == 202
    consumer.process_task(messages.pop())
    with database.get_connection() as connection:
        assert connection.execute('SELECT count(*) FROM applicants').fetchone() == (3,)
