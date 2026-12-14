"""Controlled scraper-to-PostgreSQL-to-rendered-page flow."""
from unittest.mock import Mock
import pytest
import app
import database

pytestmark = pytest.mark.integration


def test_pull_update_render_and_overlap(db_url, records):
    """Repeated and overlapping pulls retain unique rows and update the page."""
    jobs = []
    scraper = Mock(side_effect=[records[:2], records[1:], records])
    application = app.create_app({'DATABASE_URL': db_url, 'TESTING': True},
                                scraper=scraper, task_runner=jobs.append)
    client = application.test_client()
    try:
        assert client.get('/analysis').status_code == 200
        for expected_count in [2, 4, 4]:
            response = client.post('/pull-data')
            assert response.status_code == 202
            assert response.json == {'ok': True}
            assert client.post('/update-analysis').status_code == 409
            jobs.pop()()
            assert client.post('/update-analysis').status_code == 200
            with database.get_connection() as connection:
                assert connection.execute('SELECT count(*), count(DISTINCT url) FROM applicants').fetchone() == (expected_count, expected_count)
        page = client.get('/analysis')
        assert page.status_code == 200
        assert b'25.00%' in page.data and b'33.33%' in page.data and b'100.00%' in page.data
        assert b'3.75' in page.data and b'Answer:' in page.data
    finally:
        application.extensions['session_factory'].kw['bind'].dispose()
