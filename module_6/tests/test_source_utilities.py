"""Configuration, loader helpers, and preserved command-line entry points."""
import json
import runpy
from pathlib import Path
from unittest.mock import Mock

import psycopg
import pytest
from flask import Flask
import database
import load_data
import query_data

pytestmark = pytest.mark.db
SRC = Path(__file__).resolve().parents[1] / 'src'


@pytest.mark.parametrize('value', ['', 'sqlite:///bad.db'])
def test_invalid_database_configuration(monkeypatch, value):
    """Missing URLs and non-PostgreSQL engines fail clearly."""
    monkeypatch.delenv('DATABASE_URL', raising=False)
    with pytest.raises(ValueError, match='DATABASE_URL'):
        database.database_url(value)


def test_url_override(monkeypatch):
    """Production ignores DATABASE_URL; explicit URL overrides remain available for tests."""
    monkeypatch.setenv('DATABASE_URL', 'postgresql:///environment_test')
    monkeypatch.delenv('DB_HOST', raising=False)
    assert database.database_url().database == 'environment_test'
    assert database.database_url('postgresql+psycopg:///override_test').database == 'override_test'


@pytest.mark.parametrize('value', [None, '', 'invalid'])
def test_invalid_dates(value):
    """Missing and unparseable dates retain the original nullable behavior."""
    assert load_data.parse_date(value) is None


@pytest.mark.parametrize('record, expected', [({}, None), ({'program': 'CS'}, 'CS'),
                                            ({'university': 'JHU'}, 'JHU')])
def test_partial_program(record, expected):
    """A single available name survives original-program normalization."""
    assert load_data.original_program(record) == expected


def test_json_load(db_url, records, tmp_path, monkeypatch, capsys):
    """Initial-file loading shares the same idempotent insertion path."""
    assert load_data.DATA_FILE == SRC / 'data' / 'applicant_data.json'
    source = tmp_path / 'records.json'
    source.write_text(json.dumps(records))
    monkeypatch.setattr(load_data, 'DATA_FILE', source)
    with database.get_connection() as connection:
        assert load_data.load_records(connection) == 4
        assert load_data.load_records(connection) == 0
    assert 'New records inserted: 0' in capsys.readouterr().out


def test_loader_cli(db_url, records, monkeypatch, capsys):
    """The loader script initializes and loads through its actual main guard."""
    real_open = Path.open

    def fixture_open(path, *args, **kwargs):
        """Substitute a small fixture for the historical source dataset."""
        if path.name == 'applicant_data.json':
            from io import StringIO
            return StringIO(json.dumps(records))
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', fixture_open)
    runpy.run_path(str(SRC / 'db' / 'load_data.py'), run_name='__main__')
    assert 'Total records in applicants table: 4' in capsys.readouterr().out


@pytest.mark.parametrize('module', [load_data, query_data])
def test_cli_database_error(module, monkeypatch, capsys):
    """Command-line database failures are reported without a traceback."""
    monkeypatch.setattr(module, 'get_connection', Mock(side_effect=psycopg.OperationalError('unavailable')))
    if module is load_data:
        with pytest.raises(SystemExit) as error:
            module.main()
        assert error.value.code == 1
    else:
        module.main()
    assert 'Database error: unavailable' in capsys.readouterr().out


@pytest.mark.parametrize('filename', ['query_data.py', 'orm_queries.py'])
def test_query_cli(db_url, records, filename, capsys):
    """Both real query scripts print the preserved analyses against PostgreSQL."""
    load_data.insert_records(records)
    runpy.run_path(str(SRC / ('worker' if filename == 'query_data.py' else 'web') / filename), run_name='__main__')
    output = capsys.readouterr().out
    assert 'QUESTION 1' in output and 'QUESTION 10' in output
    assert '33.33%' in output


@pytest.mark.web
def test_app_cli(monkeypatch):
    """The executable app starts Flask with its reloader disabled."""
    for name, value in dict(DB_HOST='localhost', DB_PORT='5432', DB_NAME='unused_test',
                            DB_USER='test_user', DB_PASSWORD='test_placeholder').items():
        monkeypatch.setenv(name, value)
    run = Mock()
    monkeypatch.setattr(Flask, 'run', run)
    runpy.run_path(str(SRC / 'web' / 'app.py'), run_name='__main__')
    run.assert_called_once_with(host="0.0.0.0", port=8080, debug=False, use_reloader=False)
