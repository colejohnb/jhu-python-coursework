"""Test DB_* configuration with synthetic credentials and no real connections."""
from unittest.mock import Mock
import pytest
from sqlalchemy.engine import make_url
import app
import database

pytestmark = pytest.mark.db


@pytest.fixture
def environment(monkeypatch):
    """Supply all configuration independently of the developer's environment."""
    values = dict(DB_HOST='localhost', DB_PORT='5432', DB_NAME='example_test',
                  DB_USER='example_role', DB_PASSWORD='synthetic:@/?#% password')
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv('DATABASE_URL', raising=False)
    return values


def test_environment_url(environment, monkeypatch):
    """Special characters survive URL construction; legacy settings are ignored."""
    monkeypatch.delenv('DATABASE_URL', raising=False)
    url = database.database_url()
    assert (url.host, url.port, url.database, url.username, url.password) == (
        'localhost', 5432, 'example_test', 'example_role', environment['DB_PASSWORD'])
    assert make_url(url.render_as_string(hide_password=False)) == url
    assert environment['DB_PASSWORD'] not in repr(url)


@pytest.mark.parametrize('name', ['DB_HOST', 'DB_PORT', 'DB_NAME', 'DB_USER', 'DB_PASSWORD'])
@pytest.mark.parametrize('value', [None, '', '   '])
def test_required_environment(environment, monkeypatch, name, value):
    """Missing fields identify variable names without echoing credentials."""
    if value is None:
        monkeypatch.delenv(name)
    else:
        monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=name) as error:
        database.database_url()
    assert environment['DB_PASSWORD'] not in str(error.value)


@pytest.mark.parametrize('port', ['abc', '1.5', '0', '-1', '65536'])
def test_invalid_port(environment, monkeypatch, port):
    """Noninteger and out-of-range ports produce clear errors."""
    monkeypatch.setenv('DB_PORT', port)
    with pytest.raises(ValueError, match='DB_PORT must be an integer between 1 and 65535'):
        database.database_url()


def test_explicit_override(environment, monkeypatch):
    """Explicit strings and URL objects bypass incomplete production configuration."""
    monkeypatch.delenv('DB_HOST')
    url = make_url('postgresql:///override_test')
    assert database.database_url(url) == url
    assert database.database_url(str(url)) == url


def test_driver_configuration(environment, monkeypatch):
    """Both drivers receive intact synthetic passwords."""
    connect = Mock()
    engine = Mock()
    monkeypatch.setattr(database.psycopg, 'connect', connect)
    monkeypatch.setattr(database, 'create_engine', engine)
    database.get_connection()
    assert make_url(connect.call_args.args[0]).password == environment['DB_PASSWORD']
    database.create_session_factory()
    assert engine.call_args.args[0].password == environment['DB_PASSWORD']
    assert engine.call_args.args[0].drivername == 'postgresql+psycopg'


@pytest.mark.web
@pytest.mark.parametrize('override', [False, True])
def test_app_config_hides_credentials(environment, fake_sessions, override):
    """Configuration and rendered pages do not expose connection credentials."""
    config = {'TESTING': True}
    if override:
        config['DATABASE_URL'] = database.database_url().render_as_string(hide_password=False)
    application = app.create_app(config, session_factory=fake_sessions)
    assert 'DATABASE_URL' not in application.config
    assert environment['DB_PASSWORD'] not in repr(application.config)
    response = application.test_client().get('/analysis')
    assert response.status_code == 200
    assert environment['DB_PASSWORD'] not in response.get_data(as_text=True)


def test_invalid_override_does_not_echo_secret():
    """Malformed URL errors do not echo supplied secrets."""
    with pytest.raises(ValueError, match='Invalid DATABASE_URL override') as error:
        database.database_url('synthetic-secret-not-a-url')
    assert 'synthetic-secret' not in str(error.value)
