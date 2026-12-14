"""Offline HTML parsing and capture workflows with a fake browser."""
import builtins
import runpy
from pathlib import Path
from unittest.mock import Mock

import pytest
from selenium import webdriver
import scrape

pytestmark = pytest.mark.integration


def page(number=1, next_url=None):
    """Build representative HTML with all supported academic details."""
    next_link = f'<a href="{next_url}">Next</a>' if next_url else ''
    return f'''<table><tbody>
    <tr><td>JHU</td><td>Computer Science PhD</td><td>Sep 12, 2026</td>
        <td>Accepted on September 12</td><td><a href="/result/{number}">Details</a></td></tr>
    <tr><td colspan="100%"><span>International</span><span>GPA</span><span>3.8</span>
        <span>GRE</span><span>165</span><span>GRE V</span><span>160</span>
        <span>GRE AW</span><span>4.5</span><span>Fall 2026</span></td></tr>
    <tr><td colspan="100%">Helpful comment</td></tr>
    </tbody></table>{next_link}'''


@pytest.fixture
def files(tmp_path, monkeypatch):
    """Redirect every scraper file operation to disposable paths."""
    monkeypatch.setattr(scrape, 'RAW_HTML_DIR', tmp_path / 'raw')
    monkeypatch.setattr(scrape, 'OUTPUT_FILE', tmp_path / 'data.json')
    return tmp_path


@pytest.fixture
def browser(monkeypatch):
    """Replace Chrome, prompts, and delays while retaining real parsing logic."""
    driver = Mock()
    driver.page_source = page()
    chrome = Mock(return_value=driver)
    monkeypatch.setattr(webdriver, 'Chrome', chrome)
    monkeypatch.setattr(builtins, 'input', Mock(return_value=''))
    delay = Mock()
    monkeypatch.setattr(scrape.time, 'sleep', delay)
    return driver, chrome, delay


def test_parse_fields_and_malformed_rows():
    """Parser groups supplemental rows and extracts every supported field."""
    html = page().replace('</tbody>', '<tr><td>Malformed</td></tr></tbody>')
    records = scrape.scrape_data(html)
    assert len(records) == 1
    record = records[0]
    assert {key: record[key] for key in ['university', 'program', 'degree', 'gpa', 'gre', 'gre_v', 'gre_aw', 'term', 'applicant_type', 'comments']} == {
        'university': 'JHU', 'program': 'Computer Science', 'degree': 'PhD',
        'gpa': '3.8', 'gre': '165', 'gre_v': '160', 'gre_aw': '4.5',
        'term': 'Fall 2026', 'applicant_type': 'International', 'comments': 'Helpful comment'}
    assert record['url'] == 'https://www.thegradcafe.com/result/1'
    assert record['acceptance_date'] == 'September 12'
    assert scrape.parse_degree('Physics') == ('Physics', None)
    assert scrape.parse_status_dates('Rejected on September 13') == (None, 'September 13')
    assert scrape.parse_status_dates('Waitlisted') == (None, None)
    assert not scrape.page_contains_results('<html>Verification</html>')
    assert not scrape.page_contains_results('<tbody></tbody>')
    with pytest.raises(ValueError, match='results table'):
        scrape.scrape_data('No table')


@pytest.mark.parametrize('url, expected', [('https://www.thegradcafe.com/survey', True),
                                         ('https://thegradcafe.com/survey', True),
                                         ('https://evil.test/survey', False),
                                         ('ftp://thegradcafe.com/survey', False)])
def test_url_validation(url, expected):
    """Only supported schemes and exact GradCafe hosts are accepted."""
    assert scrape.is_gradcafe_url(url) is expected


def test_pagination():
    """Pagination uses the actual Next link and rejects off-site links."""
    assert scrape.get_next_page_url('<a href="/old">Previous</a><a href="/survey?p=2">Next</a>') == 'https://www.thegradcafe.com/survey?p=2'
    assert scrape.get_next_page_url('<a href="https://evil.test">Next</a>') is None


def test_file_roundtrip_and_discovery(files):
    """Saved pages sort numerically and preserve Unicode content."""
    for name in ['page_0010.html', 'page_0002.html', 'page_invalid.html']:
        scrape.save_html('Résumé', scrape.RAW_HTML_DIR / name)
    assert [number for number, _ in scrape.get_saved_pages()] == [2, 10]
    assert scrape.load_html(scrape.RAW_HTML_DIR / 'page_0002.html') == 'Résumé'
    scrape.save_data([{'comment': 'Résumé'}], scrape.OUTPUT_FILE)
    assert scrape.load_data(scrape.OUTPUT_FILE) == [{'comment': 'Résumé'}]


def test_parse_saved_pages(files, capsys):
    """Parsing skips invalid pages and removes repeated result URLs."""
    scrape.parse_saved_pages()
    assert 'No saved HTML' in capsys.readouterr().out
    for number, html in enumerate([page(), page(), 'invalid'], 1):
        scrape.save_html(html, scrape.RAW_HTML_DIR / f'page_{number}.html')
    scrape.parse_saved_pages()
    assert len(scrape.load_data(scrape.OUTPUT_FILE)) == 1
    assert 'Skipping page 3' in capsys.readouterr().out


@pytest.mark.parametrize('operation', ['capture_pages', 'refresh_pages'])
def test_capture_multiple_pages(files, browser, operation):
    """A fake browser traverses pagination and always closes after capture."""
    driver, chrome, delay = browser
    pages = iter([page(1, '/survey?p=2'), page(2)])

    def navigate(url):
        """Advance the fake page only when the implementation navigates."""
        driver.page_source = next(pages)

    driver.get.side_effect = navigate
    result = getattr(scrape, operation)(max_pages=3, delay=5)
    assert driver.get.call_count == 2
    delay.assert_called_once_with(5)
    driver.quit.assert_called_once_with()
    if operation == 'refresh_pages':
        assert len(result) == 2
    else:
        assert len(scrape.get_saved_pages()) == 2


@pytest.mark.parametrize('operation', ['capture_pages', 'refresh_pages'])
@pytest.mark.parametrize('html', ['verification', page(1, '/survey?p=2')])
def test_capture_stop_conditions(files, browser, operation, html):
    """Capture stops on invalid content or the requested page limit."""
    driver, _, delay = browser
    driver.page_source = html
    getattr(scrape, operation)(max_pages=1, delay=5)
    assert driver.get.call_count == 1
    delay.assert_not_called()
    driver.quit.assert_called_once_with()


@pytest.mark.parametrize('operation', ['capture_pages', 'refresh_pages'])
def test_browser_failure_closes(files, browser, operation):
    """Navigation errors propagate while the browser is still cleaned up."""
    driver, _, _ = browser
    driver.get.side_effect = RuntimeError('navigation failed')
    with pytest.raises(RuntimeError, match='navigation failed'):
        getattr(scrape, operation)(max_pages=2, delay=5)
    driver.quit.assert_called_once_with()


@pytest.mark.parametrize('operation', ['capture_pages', 'refresh_pages'])
def test_missing_selenium(monkeypatch, operation):
    """An unavailable optional browser dependency produces installation guidance."""
    real_import = builtins.__import__

    def missing(name, *args, **kwargs):
        """Simulate Selenium being absent without changing the environment."""
        if name == 'selenium':
            raise ImportError('not installed')
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', missing)
    with pytest.raises(ImportError, match='pip install selenium'):
        getattr(scrape, operation)(max_pages=1, delay=0)


@pytest.mark.parametrize('max_pages, next_url', [(1, '/survey?p=2'), (3, None), (2, '/survey?p=2')])
def test_resume_capture(files, browser, max_pages, next_url):
    """Existing captures either resume at Next or return without a browser."""
    scrape.save_html(page(1, next_url), scrape.RAW_HTML_DIR / 'page_0001.html')
    driver, chrome, _ = browser
    scrape.capture_pages(max_pages=max_pages, delay=5)
    if max_pages == 2:
        driver.get.assert_called_once_with('https://www.thegradcafe.com/survey?p=2')
        assert len(scrape.get_saved_pages()) == 2
    else:
        chrome.assert_not_called()


def test_capture_defensive_url_check(files, browser, monkeypatch):
    """The capture boundary still rejects an unsafe pagination-provider result."""
    monkeypatch.setattr(scrape, 'get_next_page_url', lambda html: 'https://evil.test')
    scrape.capture_pages(max_pages=3, delay=5)
    browser[0].get.assert_called_once_with(scrape.START_URL)
    browser[0].quit.assert_called_once_with()


def test_refresh_deduplicates(files, browser):
    """Overlapping pages return each result URL once."""
    browser[0].page_source = page(1, '/survey?p=2')
    assert len(scrape.refresh_pages(max_pages=2, delay=5)) == 1


def test_cli_help(monkeypatch, capsys):
    """The actual script entry point provides usage when no mode is selected."""
    monkeypatch.setattr('sys.argv', ['scrape.py'])
    runpy.run_path(str(Path(scrape.__file__)), run_name='__main__')
    assert '--capture' in capsys.readouterr().out


def test_cli_dispatch(monkeypatch):
    """CLI arguments are passed to capture and parse operations."""
    capture, parse = Mock(), Mock()
    monkeypatch.setattr(scrape, 'capture_pages', capture)
    monkeypatch.setattr(scrape, 'parse_saved_pages', parse)
    monkeypatch.setattr('sys.argv', ['scrape.py', '--capture', '--parse', '--max-pages', '2', '--delay', '0'])
    scrape.main()
    capture.assert_called_once_with(max_pages=2, delay=0)
    parse.assert_called_once_with()
