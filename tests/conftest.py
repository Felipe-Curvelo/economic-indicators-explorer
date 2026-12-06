from datetime import datetime, timezone
from decimal import Decimal
import json
import pytest
from economic_api.snapshot import GOLD_TABLE, SERIES


@pytest.fixture
def serving_export(tmp_path):
    """Invented data for local tests; never official FRED observations."""
    rows = []
    for series_id, values in {
        "CPIAUCSL": ["100.00", "102.00", "103.00"],
        "UNRATE": ["5.00", "5.25", "5.00"],
        "FEDFUNDS": ["4.00", "4.10", "4.10"],
    }.items():
        for index, value in enumerate(values):
            previous = values[index - 1] if index else None
            delta = str(Decimal(value) - Decimal(previous)) if previous else None
            percent = str((Decimal(value) / Decimal(previous) - 1) * 100) if previous else None
            rows.append({
                "provider": "FRED", "series_id": series_id,
                "observation_period": f"2025-{index + 1:02d}-01",
                "value": value, "unit": SERIES[series_id][1],
                "seasonal_adjustment": SERIES[series_id][2],
                "producer": "Synthetic test producer",
                "acquired_at": "2026-01-01T10:00:00+00:00",
                "capture_id": "synthetic-capture", "row_status": "valid",
                "response_sha256": "synthetic-response-hash", "response_path": "/synthetic",
                "previous_period": f"2025-{index:02d}-01" if index else None,
                "previous_value": previous,
                "change_index_points": delta if series_id == "CPIAUCSL" else None,
                "change_percent": percent if series_id == "CPIAUCSL" else None,
                "change_percentage_points": delta if series_id != "CPIAUCSL" else None,
            })
    payload = {
        "format_version": 1, "source_table": GOLD_TABLE,
        "dbt_invocation_id": "synthetic-build",
        "dbt_built_at": "2026-01-01T10:30:00+00:00",
        "exported_at": "2026-01-01T11:00:00+00:00",
        "row_count": len(rows), "rows": rows,
    }
    path = tmp_path / "gold-export.json"
    path.write_text(json.dumps(payload))
    return path