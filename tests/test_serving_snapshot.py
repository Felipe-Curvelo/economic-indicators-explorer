import json
import sqlite3
import pytest
from economic_api.snapshot import publish_snapshot


def read_metadata(path):
    connection = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        return json.loads(connection.execute("SELECT document FROM snapshot_metadata").fetchone()[0])
    finally:
        connection.close()


def test_publish_preserves_values_and_provenance(serving_export, tmp_path):
    destination = tmp_path / "current.sqlite3"
    result = publish_snapshot(serving_export, destination)
    assert result["row_count"] == 9
    assert result["latest_observation_period"] == "2025-03-01"
    assert result["dbt_invocation_id"] == "synthetic-build"
    assert result["published_at"] != result["latest_acquired_at"]
    connection = sqlite3.connect(destination)
    try:
        connection.row_factory = sqlite3.Row
        row = connection.execute(
            "SELECT value, change_percent FROM observations "
            "WHERE series_id='CPIAUCSL' AND observation_period='2025-01-01'"
        ).fetchone()
        assert tuple(row) == ("100.00", None)
        stored = [dict(row) for row in connection.execute(
            "SELECT * FROM observations ORDER BY series_id, observation_period"
        )]
        expected = sorted(json.loads(serving_export.read_text())["rows"],
                          key=lambda row: (row["series_id"], row["observation_period"]))
        assert stored == expected
    finally:
        connection.close()


@pytest.mark.parametrize("defect", [
    "duplicate", "missing_series", "missing_month", "bad_number", "wrong_unit",
])
def test_invalid_replacement_keeps_last_snapshot(serving_export, tmp_path, defect):
    destination = tmp_path / "current.sqlite3"
    original = publish_snapshot(serving_export, destination)
    original_bytes = destination.read_bytes()
    payload = json.loads(serving_export.read_text())
    if defect == "duplicate":
        payload["rows"].append(dict(payload["rows"][0]))
    elif defect == "missing_series":
        payload["rows"] = [r for r in payload["rows"] if r["series_id"] != "UNRATE"]
    elif defect == "missing_month":
        payload["rows"].pop(1)
    elif defect == "bad_number":
        payload["rows"][0]["value"] = "not-a-number"
    elif defect == "wrong_unit":
        payload["rows"][0]["unit"] = "percent"
    payload["row_count"] = len(payload["rows"])
    serving_export.write_text(json.dumps(payload))
    with pytest.raises(ValueError):
        publish_snapshot(serving_export, destination)
    assert destination.read_bytes() == original_bytes
    assert read_metadata(destination)["snapshot_id"] == original["snapshot_id"]


def test_failed_file_swap_keeps_old_snapshot(serving_export, tmp_path, monkeypatch):
    destination = tmp_path / "current.sqlite3"
    original = publish_snapshot(serving_export, destination)
    def fail_replace(*args):
        raise OSError("Simulated publication failure")
    monkeypatch.setattr("economic_api.snapshot.os.replace", fail_replace)
    with pytest.raises(OSError):
        publish_snapshot(serving_export, destination)
    assert read_metadata(destination)["snapshot_id"] == original["snapshot_id"]
    assert not list(tmp_path.glob(".candidate-*"))


def test_existing_reader_retains_old_snapshot_during_replacement(serving_export, tmp_path):
    # Run on the guide's WSL/Linux runtime; no cross-platform swap claim.
    destination = tmp_path / "current.sqlite3"
    first = publish_snapshot(serving_export, destination)
    reader = sqlite3.connect(destination.as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        assert json.loads(reader.execute("SELECT document FROM snapshot_metadata").fetchone()[0])["snapshot_id"] == first["snapshot_id"]
        second = publish_snapshot(serving_export, destination)
        assert second["snapshot_id"] != first["snapshot_id"]
        assert json.loads(reader.execute("SELECT document FROM snapshot_metadata").fetchone()[0])["snapshot_id"] == first["snapshot_id"]
        assert read_metadata(destination)["snapshot_id"] == second["snapshot_id"]
    finally:
        reader.close()