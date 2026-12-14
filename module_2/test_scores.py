"""Regression tests for the two saved GradCafe score layouts."""

import unittest
from pathlib import Path

from scrape import extract_scores, scrape_data


class ScoreTests(unittest.TestCase):
    def test_saved_page(self):
        page = Path(__file__).parent / "raw_html" / "page_0002.html"
        first, second, *_ = scrape_data(page.read_text(encoding="utf-8"))
        self.assertEqual([first[k] for k in ("gpa", "gre", "gre_v", "gre_aw")],
                         ["2.50", "170", "150", "3.00"])
        self.assertEqual(second["gpa"], "3.45")
        self.assertIsNone(second["gre"])

    def test_separate_labels_and_missing_values(self):
        self.assertEqual(extract_scores("GPA 3.40 GRE V 155"), {"gpa": "3.40", "gre_v": "155"})
        self.assertEqual(extract_scores("American GPA GRE AW"), {})
