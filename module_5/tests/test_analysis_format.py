"""Formatting checks using controlled query results."""
import re
from bs4 import BeautifulSoup
import pytest
import app

pytestmark = pytest.mark.analysis


@pytest.mark.parametrize('percentage, expected', [(None, '0.00%'), (0, '0.00%'),
                                                 (100 / 3, '33.33%'), (2 / 3, '0.67%'), (100, '100.00%')])
def test_percentage_and_missing_averages(make_app, fake_sessions, percentage, expected):
    """All percentage fields use two decimals while absent averages say N/A."""
    session = fake_sessions.return_value.__enter__.return_value
    session.scalar.side_effect = [0, percentage, None, percentage, None, 0, 0, 0, percentage]
    response = make_app().test_client().get('/analysis')
    assert response.status_code == 200
    text = response.get_data(as_text=True)
    assert re.findall(r'\d+(?:\.\d+)?%', text) == [expected] * 3
    assert text.count('N/A') == 8
    soup = BeautifulSoup(text, 'html.parser')
    cards = soup.select('.analysis-grid > article.card')
    assert len(cards) == 11
    for card in cards:
        assert card.get_text().count('Answer:') == 1, card.h2.get_text()
    assert [label.get_text(strip=True) for label in cards[2].select('strong')] == [
        'Answer:', 'GPA:', 'GRE Quantitative:', 'GRE Verbal:', 'GRE Analytical Writing:']
    assert [label.get_text(strip=True) for label in cards[10].select('strong')] == [
        'Answer:', 'Accepted:', 'Rejected:']
    answer = cards[8].select_one('.answer-area')
    assert 'Answer:' in answer.get_text()
    assert 'Difference from original fields:' in answer.get_text()


@pytest.mark.parametrize('value, expected', [(None, 'N/A'), (0, '0.00'), (3.456, '3.46')])
def test_average(value, expected):
    """Distinguish absent averages from a measured zero."""
    assert app.format_average(value) == expected
