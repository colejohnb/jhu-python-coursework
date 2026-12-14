"""Exercise failure and sparse result handling without a running database."""

import unittest
from unittest.mock import patch

import psycopg
from sqlalchemy.exc import OperationalError

import app
import load_data


class AnalysisTests(unittest.TestCase):
    def test_failed_loader(self):
        with patch.object(load_data, "get_connection", side_effect=psycopg.Error("offline")):
            with self.assertRaises(SystemExit) as exc:
                load_data.main()
            self.assertNotEqual(exc.exception.code, 0)

    def test_retry(self):
        with patch.object(app, "Session", side_effect=OperationalError(None, None, Exception())), \
                self.assertLogs(app.app.logger, level="ERROR"):
            response = app.app.test_client().get("/")
        self.assertEqual(response.status_code, 503)
        self.assertIn(b"retry", response.data)

    def test_missing_group_and_averages(self):
        with patch.object(app, "Session") as factory:
            session = factory.return_value.__enter__.return_value
            session.scalar.side_effect = [0, None, None, None, None, 0, 0, 0, None]
            session.execute.return_value.one.return_value = (None,) * 4
            session.execute.return_value.all.return_value = [("Accepted", 3.5)]
            results = app.get_analysis_results()
        self.assertEqual(results["q1"], "0")
        self.assertEqual(results["q2"], "N/A")
        self.assertEqual(results["q11_accepted"], "3.50")
        self.assertEqual(results["q11_rejected"], "N/A")
