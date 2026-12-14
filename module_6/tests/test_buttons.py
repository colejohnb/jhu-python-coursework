"""Both buttons publish work; the web never executes worker handlers."""
from unittest.mock import Mock
from bs4 import BeautifulSoup
import pytest
import app
from publisher import PublishError

pytestmark = pytest.mark.buttons


@pytest.mark.parametrize('route,kind,payload', [
    ('/pull-data', 'scrape_new_data', {'max_pages': 3, 'delay': 5}),
    ('/update-analysis', 'recompute_analytics', None),
])
def test_enqueue(make_app, monkeypatch, route, kind, payload):
    publisher = Mock()
    monkeypatch.setattr(app, 'publish_task', publisher)
    client = make_app().test_client()
    for _ in range(2):
        response = client.post(route)
        assert response.status_code == 202 and response.json == {'ok': True, 'message': 'Request queued.'}
    if payload is None:
        publisher.assert_called_with(kind)
    else:
        publisher.assert_called_with(kind, payload)
    assert publisher.call_count == 2
    assert client.get('/analysis').status_code == 200


@pytest.mark.parametrize('route,kind,payload', [
    ('/pull-data', 'scrape_new_data', {'max_pages': 3, 'delay': 5}),
    ('/update-analysis', 'recompute_analytics', None),
])
def test_browser_returns_to_dashboard(make_app, monkeypatch, route, kind, payload):
    publisher = Mock()
    monkeypatch.setattr(app, 'publish_task', publisher)
    client = make_app().test_client()
    response = client.post(route, headers={'Accept': 'text/html'}, follow_redirects=True)
    assert len(response.history) == 1
    assert response.history[0].status_code == 303
    assert response.history[0].headers['Location'] == '/analysis'
    assert response.request.method == 'GET' and response.request.path == '/analysis'
    assert response.status_code == 200 and response.mimetype == 'text/html'
    page = BeautifulSoup(response.data, 'html.parser')
    assert 'Request queued.' in page.select_one('.status-message').get_text()
    assert len(page.select('article.card')) == 11
    if payload is None:
        publisher.assert_called_once_with(kind)
    else:
        publisher.assert_called_once_with(kind, payload)
    client.get('/analysis')
    assert publisher.call_count == 1  # Refreshing the redirected GET cannot resubmit work.


@pytest.mark.parametrize('accept', ['application/json', '*/*'])
def test_api_acceptance_is_not_redirected(make_app, accept):
    response = make_app().test_client().post('/pull-data', headers={'Accept': accept})
    assert response.status_code == 202
    assert response.json == {'ok': True, 'message': 'Request queued.'}
    assert 'Location' not in response.headers


@pytest.mark.parametrize('route', ['/pull-data', '/update-analysis'])
@pytest.mark.parametrize('accept', ['text/html', 'application/json'])
def test_broker_failure(make_app, monkeypatch, route, accept):
    monkeypatch.setattr(app, 'publish_task', Mock(side_effect=PublishError('unavailable')))
    response = make_app().test_client().post(route, headers={'Accept': accept})
    assert response.status_code == 503
    assert 'error' in response.json
    assert 'Location' not in response.headers
    assert 'Request queued.' not in response.get_data(as_text=True)


@pytest.mark.parametrize("pages", ["1", "17", "100", "0", "101", "-1", "", "1.2", "true", ["2","3"]])
def test_page_count(make_app, monkeypatch, pages):
    publish = Mock()
    monkeypatch.setattr(app, "publish_task", publish)
    response = make_app().test_client().post("/pull-data", data={"max_pages": pages})
    if pages in ("1", "17", "100"):
        assert response.status_code == 202
        publish.assert_called_once_with("scrape_new_data", {"max_pages": int(pages), "delay": 5})
    else:
        assert response.status_code == 400
        publish.assert_not_called()


def test_json_pages(make_app, monkeypatch):
    publish = Mock()
    monkeypatch.setattr(app, "publish_task", publish)
    client = make_app().test_client()
    for data in [[], {"max_pages": True}, {"max_pages": 101}, {"max_pages": "7"}]:
        assert client.post("/pull-data", json=data).status_code == 400
    publish.assert_not_called()
    assert client.post("/pull-data", json={"max_pages": 7}).status_code == 202
    publish.assert_called_once_with("scrape_new_data", {"max_pages": 7, "delay": 5})
