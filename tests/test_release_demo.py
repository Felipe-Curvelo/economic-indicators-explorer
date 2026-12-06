from pathlib import Path
from fastapi.testclient import TestClient
from economic_api.main import create_app
from economic_api.snapshot import publish_snapshot


def test_release_fixture_is_labelled_synthetic(tmp_path):
    fixture = Path(__file__).resolve().parents[1] / 'fixtures/serving/synthetic-gold-export.json'
    path = tmp_path / 'demo.sqlite3'
    metadata = publish_snapshot(fixture, path)
    assert metadata['data_kind'] == 'synthetic_demo' and metadata['row_count'] == 9
    with TestClient(create_app(path)) as client:
        result = client.get('/data-status').json()
        assert result['data_kind'] == 'synthetic_demo'
        assert client.get('/indicators/CPIAUCSL/observations').json()['count'] == 3


def test_original_serving_fixture_defaults_to_fred_acquisition(serving_export, tmp_path):
    metadata = publish_snapshot(serving_export, tmp_path/'current.sqlite3')
    assert metadata['data_kind'] == 'fred_acquisition'