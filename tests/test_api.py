import json
from decimal import Decimal
from fastapi.testclient import TestClient
from economic_api.main import create_app
from economic_api.snapshot import publish_snapshot


def test_discovery_filtering_and_status(serving_export, tmp_path):
    destination = tmp_path / "current.sqlite3"
    published = publish_snapshot(serving_export, destination)
    with TestClient(create_app(destination)) as client:
        discovery = client.get("/indicators")
        assert discovery.status_code == 200
        assert {r["series_id"] for r in discovery.json()["indicators"]} == {"CPIAUCSL", "UNRATE", "FEDFUNDS"}
        response = client.get("/indicators/CPIAUCSL/observations", params={"start": "2025-02-01", "end": "2025-03-01"})
        assert response.status_code == 200
        body = response.json()
        assert body["snapshot_id"] == published["snapshot_id"]
        assert body["count"] == 2
        assert [r["observation_period"] for r in body["observations"]] == ["2025-02-01", "2025-03-01"]
        assert body["observations"][0]["value"] == "102.00"
        assert "response_path" not in body["observations"][0]
        status = client.get("/data-status").json()
        assert status["snapshot_id"] == published["snapshot_id"]
        assert status["row_count"] == 9 and status["source_publication_at"] is None
        assert client.get("/indicators/UNKNOWN/observations").status_code == 404
        assert client.get("/indicators/CPIAUCSL/observations?start=bad-date").status_code == 422
        assert client.get("/indicators/CPIAUCSL/observations?start=2025-03-01&end=2025-01-01").status_code == 422
        assert client.get("/indicators/CPIAUCSL/observations?start=2030-01-01").json()["count"] == 0


def test_missing_snapshot_returns_unavailable(tmp_path):
    with TestClient(create_app(tmp_path / "absent.sqlite3")) as client:
        assert client.get("/data-status").status_code == 503
        assert client.get("/indicators").status_code == 503


def test_api_keeps_last_good_data_and_sees_valid_replacement(serving_export, tmp_path):
    destination = tmp_path / "current.sqlite3"
    first = publish_snapshot(serving_export, destination)
    with TestClient(create_app(destination)) as client:
        payload = json.loads(serving_export.read_text())
        payload["rows"][0]["value"] = "invalid"
        serving_export.write_text(json.dumps(payload))
        try:
            publish_snapshot(serving_export, destination)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid replacement was accepted")
        assert client.get("/data-status").json()["snapshot_id"] == first["snapshot_id"]
        payload["rows"][0]["value"] = "101.00"
        payload["rows"][1]["previous_value"] = "101.00"
        payload["rows"][1]["change_index_points"] = "1.00"
        payload["rows"][1]["change_percent"] = str((Decimal("102") / Decimal("101") - 1) * 100)
        serving_export.write_text(json.dumps(payload))
        second = publish_snapshot(serving_export, destination)
        assert client.get("/data-status").json()["snapshot_id"] == second["snapshot_id"]
        assert client.get("/indicators/CPIAUCSL/observations").json()["observations"][0]["value"] == "101.00"