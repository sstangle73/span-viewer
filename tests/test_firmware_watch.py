"""ingester/firmware_watch.py against a fake panel: it asks the v2 status
endpoint with no login, so it keeps working once the v1 API and its
credentials are gone."""

import json
from types import SimpleNamespace

import pytest

from ingester import firmware_watch


@pytest.fixture
def panel(monkeypatch, tmp_path):
    calls = []

    def get(url, **kw):
        calls.append((url, kw))
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {'firmwareVersion': 'spanos3/r202645/02'})

    monkeypatch.setattr(firmware_watch, 'SPAN_BASE_URL', 'http://panel.test')
    monkeypatch.setattr(firmware_watch, 'STATE_PATH', tmp_path / 'state.json')
    monkeypatch.setattr(firmware_watch, 'NTFY', None)
    monkeypatch.setattr(firmware_watch.requests, 'get', get)
    return SimpleNamespace(calls=calls, state=tmp_path / 'state.json')


def test_asks_v2_status_without_a_login(panel):
    assert firmware_watch.main() == 0
    [(url, kw)] = panel.calls
    assert url == 'http://panel.test/api/v2/status'
    assert 'headers' not in kw
    assert json.loads(panel.state.read_text())['firmware_version'] == 'spanos3/r202645/02'


def test_no_address_is_an_error_and_keeps_the_state(panel, monkeypatch):
    monkeypatch.setattr(firmware_watch, 'SPAN_BASE_URL', '')
    assert firmware_watch.main() == 1
    assert panel.calls == []
    assert not panel.state.exists()


def test_a_change_is_pushed_once(panel, monkeypatch):
    pushed = []
    monkeypatch.setattr(firmware_watch, '_post_ntfy',
                        lambda title, *a, **kw: pushed.append(title))
    panel.state.write_text(json.dumps(
        {'firmware_version': 'spanos3/r202639/04', 'migration_alerted': True}))
    assert firmware_watch.main() == 0
    assert firmware_watch.main() == 0
    assert pushed == ['SPAN panel firmware changed']
