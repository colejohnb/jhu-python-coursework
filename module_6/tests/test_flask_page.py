"""Page contracts for both supported Flask URLs."""
import pytest
from bs4 import BeautifulSoup

pytestmark = pytest.mark.web


@pytest.mark.parametrize('route', ['/', '/analysis'])
def test_analysis_page(make_app, route):
    """Both URLs show answers and submit controls with stable selectors."""
    response = make_app().test_client().get(route)
    assert response.status_code == 200
    soup = BeautifulSoup(response.data, 'html.parser')
    assert 'Analysis' in soup.get_text()
    cards = soup.select('.analysis-grid > article.card')
    assert len(cards) == 11
    for card in cards:
        assert card.get_text().count('Answer:') == 1, card.h2.get_text()
    for selector, label in [('pull-data-btn', 'Pull Data'), ('update-analysis-btn', 'Update Analysis')]:
        button = soup.select_one(f'button[data-testid="{selector}"]')
        assert button.get_text(strip=True) == label
        assert not button.has_attr('disabled')
