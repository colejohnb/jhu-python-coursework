"""Controlled refresh execution, rejection, and failure cleanup."""
from unittest.mock import Mock
from bs4 import BeautifulSoup
import pytest
import app

pytestmark = pytest.mark.buttons


def test_success(make_app, records):
    """A synchronous pull invokes both dependencies and honors the acceptance contract."""
    scraper = Mock(return_value=records)
    loader = Mock(return_value=4)
    application = make_app(scraper=scraper, loader=loader)
    client = application.test_client()
    response = client.post('/pull-data')
    assert response.status_code == 202
    assert response.json == {'ok': True}
    scraper.assert_called_once_with(max_pages=3, delay=5)
    loader.assert_called_once_with(records)
    assert not application.extensions['refresh_status']['running']
    assert client.post('/update-analysis').status_code == 200


def test_busy_and_per_app_state(make_app, monkeypatch):
    """An explicitly queued task holds the busy state without timing tricks."""
    jobs = []
    application = make_app(task_runner=jobs.append)
    other = make_app()
    client = application.test_client()
    response = client.post('/pull-data')
    assert response.status_code == 202
    assert response.json == {'ok': True}
    soup = BeautifulSoup(client.get('/analysis').data, 'html.parser')
    for selector in ['pull-data-btn', 'update-analysis-btn']:
        assert soup.select_one(f'button[data-testid="{selector}"]').has_attr('disabled')
    analysis = Mock(side_effect=AssertionError('Busy update queried analysis'))
    with monkeypatch.context() as patch:
        patch.setattr(app, 'get_analysis_results', analysis)
        for endpoint in ['/pull-data', '/update-analysis']:
            response = client.post(endpoint)
            assert response.status_code == 409
            assert response.json == {'busy': True}
        analysis.assert_not_called()
    assert other.test_client().post('/update-analysis').status_code == 200
    jobs.pop()()
    assert client.post('/update-analysis').status_code == 200


@pytest.mark.parametrize('dependency', ['scraper', 'loader', 'task_runner'])
def test_failure_cleanup(make_app, dependency):
    """Failures release the gate and expose a useful failure status."""
    application = make_app(**{dependency: Mock(side_effect=RuntimeError('failure'))})
    client = application.test_client()
    response = client.post('/pull-data')
    assert response.status_code == 500
    if dependency == 'task_runner':
        assert response.json == {'error': 'Unable to start data retrieval.'}
    else:
        assert response.json == {'error': 'Data retrieval failed.'}
    assert application.extensions['refresh_status']['running'] is False
    assert 'failure' in application.extensions['refresh_status']['message']
    assert client.post('/update-analysis').status_code == 200


@pytest.mark.parametrize('interruption', [KeyboardInterrupt, SystemExit])
def test_interruption_propagates(make_app, interruption):
    """Cleanup does not mask interrupts that are outside Exception."""
    jobs = []
    application = make_app(task_runner=jobs.append, scraper=Mock(side_effect=interruption))
    application.test_client().post('/pull-data')
    with pytest.raises(interruption):
        jobs.pop()()
    assert application.extensions['refresh_status'] == {
        'running': False, 'message': 'Data retrieval was interrupted before completion.'}


def test_production_runner_starts_thread(monkeypatch):
    """The production adapter starts a daemon thread without running a browser."""
    thread = Mock()
    monkeypatch.setattr(app, 'Thread', thread)
    task = Mock()
    app.start_background_task(task)
    thread.assert_called_once_with(target=task, daemon=True)
    thread.return_value.start.assert_called_once_with()
    task.assert_not_called()


@pytest.mark.parametrize('dependency', ['scraper', 'loader'])
def test_background_failure_after_acceptance(make_app, dependency):
    """A later failure clears busy state without changing an already sent 202."""
    jobs = []
    application = make_app(task_runner=jobs.append,
                           **{dependency: Mock(side_effect=RuntimeError('background failure'))})
    client = application.test_client()
    response = client.post('/pull-data')
    assert response.status_code == 202
    assert response.json == {'ok': True}
    assert application.extensions['refresh_status']['running'] is True
    assert jobs.pop()() is False
    assert application.extensions['refresh_status']['running'] is False
    assert 'background failure' in application.extensions['refresh_status']['message']
    assert client.post('/update-analysis').status_code == 200
