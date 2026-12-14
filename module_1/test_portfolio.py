"""Check the private course portfolio using only Flask and the standard library."""

import json
import unittest
from html import escape
from pathlib import Path

from website import create_app


class PortfolioTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_navigation(self):
        for path in ("/", "/contact", "/projects", "/projects_publications"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_projects(self):
        source = Path(__file__).parent / "website" / "projects.json"
        projects = json.loads(source.read_text(encoding="utf-8"))
        page = self.client.get("/projects_publications").get_data(as_text=True)
        self.assertIn('href="/projects"', self.client.get("/").get_data(as_text=True))
        self.assertEqual(page, self.client.get("/projects").get_data(as_text=True))
        self.assertNotRegex(page.lower(), r"draft|pending|local only|submission|canvas|reminder")
        blocks = page.split("<article>")[1:]
        self.assertEqual(len(blocks), 13)
        self.assertEqual(len(projects), 13)
        for number, (project, block) in enumerate(zip(projects, blocks), 1):
            with self.subTest(module=number):
                self.assertEqual(project["module"], number)
                self.assertEqual(
                    project["url"],
                    f"https://github.com/colejohnb/jhu-python-coursework/tree/main/module_{number}",
                )
                for key in ("title", "overview", "learning", "url"):
                    self.assertTrue(project[key].strip())
                    self.assertIn(escape(project[key], quote=False), block)
