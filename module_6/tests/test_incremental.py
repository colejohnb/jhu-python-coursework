"""Deterministic real-PostgreSQL checks with local HTML and a fake browser."""
import json
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
pytestmark = pytest.mark.integration
import consumer
import scrape
import load_data
import database
from psycopg import sql
from selenium.webdriver.chrome.options import Options

def url(number):
    return f'https://www.thegradcafe.com/result/{number}'

def page(numbers, next_page=None, bad=None):
    rows = ''
    for number in numbers:
        gpa = 'bad-number' if number == bad else '3.8'
        rows += f'''<tr><td>JHU</td><td>Computer Science Masters</td><td>Sep 12, 2026</td>
        <td>Accepted</td><td><a href="{url(number)}">Details</a></td></tr>
        <tr><td colspan="100%"><span>American</span><span>GPA</span><span>{gpa}</span><span>Fall 2026</span></td></tr>'''
    link = '' if next_page is None else f'<a href="/survey?p={next_page}">Next</a>'
    return '<table><tbody>' + rows + '</tbody></table>' + link

class IncrementalTests(unittest.TestCase):
    def setUp(self):
        self.schema = 'incremental_' + uuid4().hex
        self.original_connection = database.get_connection
        with self.original_connection() as connection:
            connection.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(self.schema)))
        def isolated():
            connection = self.original_connection()
            connection.execute(sql.SQL('SET search_path TO {}').format(sql.Identifier(self.schema)))
            connection.commit()
            return connection
        self.connections = patch.object(load_data, 'get_connection', isolated)
        self.connections.start()
        self.consumer_connections = patch.object(consumer, "get_connection", isolated)
        self.consumer_connections.start()
        with isolated() as connection:
            load_data.create_table(connection)
            load_data._insert_records(connection, [{'url': url(100)}])
            load_data.initialize_watermark(connection, [{'url': url(100)}])

    def tearDown(self):
        self.connections.stop()
        self.consumer_connections.stop()
        with self.original_connection() as connection:
            connection.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(self.schema)))

    def state(self):
        with load_data.get_connection() as connection:
            rows = connection.execute('SELECT p_id,url FROM applicants ORDER BY p_id').fetchall()
        return rows, load_data.read_watermark()

    def browser(self, pages):
        driver = Mock()
        remaining = iter(pages)
        driver.get.side_effect = lambda _: setattr(driver, 'page_source', next(remaining))
        return driver

    def execute(self, pages, limit=3, processor=None):
        driver = self.browser(pages)
        with patch.object(scrape, '_selenium_components', return_value=(SimpleNamespace(Chrome=Mock(return_value=driver)), Options)), patch.object(scrape.time, 'sleep') as delay:
            if processor is None:
                consumer.process_task({'kind': 'scrape_new_data', 'payload': {'max_pages': limit, 'delay': 5}})
            else:
                processor()
        driver.quit.assert_called_once()
        return driver, delay

    def test_zero_new(self):
        before = self.state()
        driver, delay = self.execute([page([100, 99], 2)])
        self.assertEqual(before, self.state())
        self.assertEqual(driver.get.call_count, 1)
        delay.assert_not_called()

    def test_one_and_repeat(self):
        original_id = self.state()[0][0][0]
        self.execute([page([101, 100, 99])])
        self.assertEqual(self.state()[1], url(101))
        self.assertEqual(len(self.state()[0]), 2)
        self.assertEqual(self.state()[0][0], (original_id, url(100)))
        before = self.state()
        self.execute([page([101, 100])])
        self.assertEqual(before, self.state())

    def test_multiple_duplicates_and_delay(self):
        driver, delay = self.execute([page([103, 102, 102], 2), page([102, 101, 100, 99])])
        self.assertEqual(self.state()[1], url(103))
        self.assertEqual(len(self.state()[0]), 4)
        self.assertEqual(driver.get.call_count, 2)
        delay.assert_called_once_with(5)

    def test_maximum_marker_is_numeric(self):
        self.execute([page([102, 110, 101, 100])])
        self.assertEqual(self.state()[1], url(110))
        self.assertEqual(len(self.state()[0]), 4)

    def test_marker_sort_key_uses_url_path(self):
        self.execute([page([102, '110?ref=fixture', 101, 100])])
        self.assertEqual(self.state()[1], url('110?ref=fixture'))

    def test_page_limit_preserves_gap(self):
        pages = [page([103, 102], 2), page([101, 100])]
        driver, delay = self.execute(pages, limit=1)
        self.assertEqual(self.state()[1], url(100))
        self.assertEqual(len(self.state()[0]), 3)
        self.assertEqual(driver.get.call_count, 1)
        delay.assert_not_called()
        before = self.state()
        self.execute(pages, limit=1)
        self.assertEqual(before, self.state())
        self.execute(pages, limit=2)
        self.assertEqual(len(self.state()[0]), 4)
        self.assertEqual(self.state()[1], url(103))

    def test_missing_boundary_excludes_older(self):
        self.execute([page([101, 99, 98])])
        self.assertEqual(self.state()[1], url(100))
        self.assertEqual({r[1] for r in self.state()[0]}, {url(100), url(101)})

    def test_insert_failure_rolls_back(self):
        before = self.state()
        with self.assertRaises(Exception):
            self.execute([page([102, 101, 100], bad=101)])
        self.assertEqual(before, self.state())

    def test_clean_failure_rolls_back(self):
        before = self.state()
        with patch.object(load_data, 'parse_date', side_effect=ValueError('cleaning failure')):
            with self.assertRaises(ValueError):
                self.execute([page([101, 100])])
        self.assertEqual(before, self.state())

    def test_scrape_failure_preserves_state(self):
        before = self.state()
        with self.assertRaises(ValueError):
            self.execute([page([101], 2), '<html>Verification</html>'])
        self.assertEqual(before, self.state())

    def test_concurrent_marker_change_refused(self):
        before = self.state()[0]
        with load_data.get_connection() as connection:
            connection.execute('UPDATE scrape_watermark SET last_seen_url=%s', (url(101),))
        with self.assertRaises(RuntimeError):
            load_data.insert_incremental([{'url': url(102)}], url(100), True)
        self.assertEqual(before, self.state()[0])
        self.assertEqual(self.state()[1], url(101))

    def test_ack_after_commit_and_nack_on_failure(self):
        channel = Mock()
        method = SimpleNamespace(delivery_tag=7)
        def ack(**kwargs):
            self.assertEqual(self.state()[1], url(101))
            self.assertEqual(len(self.state()[0]), 2)
        channel.basic_ack.side_effect = ack
        body = json.dumps({'kind': 'scrape_new_data', 'ts': '2026-10-10T00:00:00+00:00', 'payload': {'max_pages': 3, 'delay': 5}}).encode()
        self.execute([page([101, 100])], processor=lambda: consumer.handle_message(channel, method, None, body))
        channel.basic_ack.assert_called_once_with(delivery_tag=7)
        channel.basic_nack.assert_not_called()
        before = self.state()
        failed = Mock()
        self.execute([page([103, 102, 101], bad=102)], processor=lambda: consumer.handle_message(failed, method, None, body))
        failed.basic_ack.assert_not_called()
        failed.basic_nack.assert_called_once_with(delivery_tag=7, requeue=False)
        self.assertEqual(before, self.state())
