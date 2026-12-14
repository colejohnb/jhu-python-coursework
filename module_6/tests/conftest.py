"""Shared deterministic records, isolated PostgreSQL tables, and network guards.

Run from the repository root with DATABASE_URL pointing to a dedicated database
whose name ends in _test or _pytest. Each database test owns a temporary schema;
no public tables or existing application data are touched.
"""

import os
import socket
import sys
from pathlib import Path
from uuid import uuid4
from unittest.mock import Mock

from psycopg import sql
import pytest
from sqlalchemy.engine import make_url

# Also support the repository-root invocation that discovers this config below it.
for directory in ('db', 'worker', 'web'):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src' / directory))
import app
import database
import load_data


def pytest_collection_modifyitems(items):
    """Reject accidentally unmarked tests rather than silently deselecting them."""
    allowed = {'web', 'buttons', 'analysis', 'db', 'integration'}
    for item in items:
        if not allowed.intersection(mark.name for mark in item.iter_markers()):
            raise pytest.UsageError(f'Missing assignment marker: {item.nodeid}')


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """Prevent Python internet connections and real Selenium browser startup."""
    from selenium import webdriver

    def blocked(*args, **kwargs):
        """Fail immediately if a test reaches an external side effect."""
        raise AssertionError('Live network/browser operations are forbidden in tests')

    monkeypatch.setattr(socket.socket, 'connect', blocked)
    monkeypatch.setattr(socket, 'create_connection', blocked)
    monkeypatch.setattr(webdriver, 'Chrome', blocked)
    monkeypatch.setattr(app, 'publish_task', Mock())


@pytest.fixture
def records():
    """Provide records covering both terms, outcomes, and nationality groups."""
    base = dict(university='Johns Hopkins University', program='Computer Science',
                comments='Fixture record', date_added='Sep 12, 2026',
                status='Accepted on September 12', term='Fall 2026',
                applicant_type='American', gpa=3.6, gre=165, gre_v=160,
                gre_aw=4.5, degree='Masters',
                **{'llm-generated-program': 'Computer Science',
                   'llm-generated-university': 'Johns Hopkins University'})
    return [dict(base, url='https://example.test/1'),
            dict(base, url='https://example.test/2', university='MIT', degree='PhD',
                 applicant_type='International', gpa=3.9,
                 **{'llm-generated-university': 'MIT'}),
            dict(base, url='https://example.test/3', status='Rejected', gpa=3.0),
            dict(base, url='https://example.test/4', term='Fall 2025')]


@pytest.fixture
def fake_sessions():
    """Return empty-data query responses without a database connection."""
    sessions = Mock()
    session = Mock()
    context = sessions.return_value
    context.__enter__ = Mock(return_value=session)
    context.__exit__ = Mock(return_value=False)
    session.execute.return_value.scalar.return_value = None
    session.scalar.return_value = 0
    session.execute.return_value.one.return_value = (None, None, None, None)
    session.execute.return_value.all.return_value = []
    return sessions


@pytest.fixture
def make_app(fake_sessions):
    """Build isolated apps with no live scraper, loader, or database by default."""
    def build(**overrides):
        """Allow each test to supply only the dependencies it exercises."""
        dependencies = dict(session_factory=fake_sessions)
        dependencies.update(overrides)
        return app.create_app({'TESTING': True, 'DATABASE_URL': 'postgresql:///unit_test'},
                              **dependencies)
    return build


@pytest.fixture
def db_url(monkeypatch):
    """Create and remove only a uniquely named schema in a dedicated test DB."""
    value = os.environ.get('DATABASE_URL')
    if not value:
        pytest.fail('Set DATABASE_URL to a dedicated PostgreSQL database ending in _test or _pytest')
    url = make_url(value)
    if not url.database or not url.database.endswith(('_test', '_pytest')):
        pytest.fail('Refusing database tests outside a dedicated _test or _pytest database')
    schema = 'pytest_' + uuid4().hex
    with database.get_connection(value) as connection:
        connection.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
    isolated = url.update_query_dict({'options': f'-csearch_path={schema}'})
    isolated_url = isolated.render_as_string(hide_password=False)
    # Explicitly inject the isolated URL; production never reads DATABASE_URL.
    resolve_url = database.database_url
    monkeypatch.setattr(database, 'database_url',
                        lambda value=None: resolve_url(isolated if value is None else value))
    try:
        with database.get_connection() as connection:
            load_data.create_table(connection)
        yield isolated_url
    finally:
        with database.get_connection(value) as connection:
            connection.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))


@pytest.fixture
def sessions(db_url):
    """Dispose the test engine after each test to release pooled connections."""
    factory = database.create_session_factory(db_url)
    yield factory
    factory.kw['bind'].dispose()
