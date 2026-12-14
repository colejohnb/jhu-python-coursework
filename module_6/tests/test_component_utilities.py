"""Independent worker helpers and failure cases excluded by the old flat suite."""
import importlib.util
import runpy
from pathlib import Path
from unittest.mock import Mock

import pytest
from flask import Flask
import load_data
import scrape

pytestmark = pytest.mark.db
SRC = Path(__file__).resolve().parents[1] / 'src'


def load_worker(name):
    spec = importlib.util.spec_from_file_location('worker_' + name, SRC / 'worker' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_independent_worker_database(monkeypatch):
    worker = load_worker('database')
    connect = Mock()
    monkeypatch.setattr(worker.psycopg, 'connect', connect)
    monkeypatch.delenv('DATABASE_URL', raising=False)
    values = dict(DB_HOST='db', DB_PORT='5432', DB_NAME='unit_test', DB_USER='worker',
                  DB_PASSWORD='synthetic:@/?# password')
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    worker.get_connection()
    connect.assert_called_once_with(host='db', port=5432, dbname='unit_test', user='worker',
                                    password=values['DB_PASSWORD'])
    for port in ['abc', '0', '65536']:
        monkeypatch.setenv('DB_PORT', port)
        with pytest.raises(ValueError):
            worker.get_connection()
    monkeypatch.delenv('DB_HOST')
    with pytest.raises(ValueError):
        worker.get_connection()
    monkeypatch.setenv('DATABASE_URL', 'postgresql:///configured_test')
    worker.get_connection()
    connect.assert_called_with('postgresql:///configured_test')
    worker.get_connection('postgresql:///explicit_test')
    connect.assert_called_with('postgresql:///explicit_test')


def test_independent_limit_helper():
    worker = load_worker('query_limits')
    for value, expected in [(None, 100), (True, 100), (1.5, 100), ('bad', 100),
                            (-1, 1), ('2', 2), (101, 100)]:
        assert worker.clamp_limit(value) == expected


def test_missing_watermark(db_url):
    with pytest.raises(RuntimeError, match='not been initialized'):
        load_data.read_watermark()


def test_web_entrypoint(monkeypatch):
    run = Mock()
    monkeypatch.setattr(Flask, 'run', run)
    runpy.run_path(str(SRC / 'web' / 'run.py'), run_name='__main__')
    run.assert_called_once_with(host='0.0.0.0', port=8080, debug=False, use_reloader=False)


def test_invalid_incremental_result_urls(monkeypatch):
    with pytest.raises(ValueError, match='Invalid GradCafe'):
        scrape.refresh_pages(last_seen_url='https://example.test/result/1', interactive=False)
    from selenium import webdriver
    driver = Mock()
    driver.page_source = '''<table><tbody><tr><td>JHU</td><td>CS Masters</td>
        <td>Sep 12, 2026</td><td>Accepted</td></tr></tbody></table>'''
    monkeypatch.setattr(webdriver, 'Chrome', Mock(return_value=driver))
    with pytest.raises(ValueError, match='Missing result URL'):
        scrape.refresh_pages(last_seen_url='https://www.thegradcafe.com/result/1', interactive=False)
    driver.quit.assert_called_once()
