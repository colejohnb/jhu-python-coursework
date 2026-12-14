"""PostgreSQL schema, inserts, atomicity, and analysis queries."""
from datetime import date
from unittest.mock import Mock
import psycopg
import pytest
import app
import database
import load_data
import models
import orm_queries
import query_data

pytestmark = pytest.mark.db


def test_schema_and_idempotency(db_url, records):
    """The preserved schema stores mapped fields and rejects duplicate URLs."""
    with database.get_connection() as connection:
        assert connection.execute('SELECT count(*) FROM applicants').fetchone()[0] == 0
        columns = connection.execute('SELECT column_name FROM information_schema.columns '
                                     'WHERE table_schema = current_schema() AND table_name = \'applicants\' '
                                     'ORDER BY ordinal_position').fetchall()
    assert [row[0] for row in columns] == list(models.Applicant.__table__.columns.keys())
    assert load_data.insert_records(records + [{}]) == 4
    assert load_data.insert_records(records) == 0
    with database.get_connection() as connection:
        row = connection.execute('SELECT program, comments, date_added, url, status, term, '
                                 'us_or_international, gpa, gre, gre_v, gre_aw, degree, '
                                 'llm_generated_program, llm_generated_university '
                                 'FROM applicants ORDER BY p_id LIMIT 1').fetchone()
    assert row == ('Johns Hopkins University Computer Science', 'Fixture record', date(2026, 9, 12),
                   records[0]['url'], 'Accepted on September 12', 'Fall 2026', 'American',
                   3.6, 165, 160, 4.5, 'Masters', 'Computer Science', 'Johns Hopkins University')


def test_later_row_rolls_back(db_url, records):
    """A failed second insert undoes the first while preserving prior batches."""
    load_data.insert_records(records[:1])
    with pytest.raises(psycopg.Error):
        load_data.insert_records([records[1], dict(records[2], gpa='not-a-number')])
    with database.get_connection() as connection:
        assert connection.execute('SELECT url FROM applicants').fetchall() == [(records[0]['url'],)]


def test_loader_failure_through_pull(db_url, sessions, records):
    """A route-triggered failed batch leaves an empty database and an idle app."""
    application = app.create_app({'DATABASE_URL': db_url, 'TESTING': True},
        session_factory=sessions, scraper=Mock(return_value=[records[0], dict(records[1], gpa='bad')]),
        task_runner=lambda task: task())
    response = application.test_client().post('/pull-data')
    assert response.status_code == 500
    assert response.json == {'error': 'Data retrieval failed.'}
    assert application.extensions['refresh_status']['running'] is False
    assert 'failed' in application.extensions['refresh_status']['message']
    with database.get_connection() as connection:
        assert connection.execute('SELECT count(*) FROM applicants').fetchone()[0] == 0


def test_queries_and_application_keys(db_url, sessions, records):
    """Raw SQL and ORM preserve the original eleven analyses on known records."""
    load_data.insert_records(records)
    with database.get_connection() as connection, sessions() as session:
        for number in range(1, 12):
            raw = getattr(query_data, f'question_{number}')(connection)
            orm = getattr(orm_queries, f'question_{number}')(session)
            if number == 3:
                assert tuple(raw) == tuple(orm)
            elif number == 11:
                assert [tuple(row) for row in raw] == [tuple(row) for row in orm]
            else:
                assert float(raw) == pytest.approx(float(orm))
    result = app.get_analysis_results(sessions)
    assert result == {'q1': '3', 'q2': '25.00%', 'q3_gpa': '3.52', 'q3_gre_q': '165.00',
                      'q3_gre_v': '160.00', 'q3_gre_aw': '4.50', 'q4': '3.30', 'q5': '100.00%',
                      'q6': '3.75', 'q7': '3', 'q8': '1', 'q9': '1', 'q9_difference': '+0',
                      'q10': '33.33%', 'q11_accepted': '3.75', 'q11_rejected': '3.00'}
