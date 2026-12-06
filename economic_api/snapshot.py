from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
import hashlib
import json
import os
import sqlite3
import tempfile
import uuid

GOLD_TABLE = "workspace.economic_indicators_gold.gold_fred_monthly_changes"
DEFAULT_DB = Path.home() / ".local/share/economic-indicators/serving/current.sqlite3"
SERIES = {
    "CPIAUCSL": ("Consumer price index", "index_points", "seasonally_adjusted"),
    "UNRATE": ("Unemployment rate", "percent", "seasonally_adjusted"),
    "FEDFUNDS": ("Effective federal funds rate", "percent", "not_seasonally_adjusted"),
}
COLUMNS = (
    "provider", "series_id", "observation_period", "value", "unit",
    "seasonal_adjustment", "producer", "acquired_at", "capture_id", "row_status",
    "response_sha256", "response_path", "previous_period", "previous_value",
    "change_index_points", "change_percent", "change_percentage_points",
)
NUMERIC = ("value", "previous_value", "change_index_points",
           "change_percent", "change_percentage_points")


def utc_timestamp(text):
    stamp = datetime.fromisoformat(text)
    if stamp.utcoffset() is None:
        raise ValueError("Timestamp must include its timezone.")
    return stamp.astimezone(timezone.utc).isoformat()


def month(text):
    period = date.fromisoformat(text)
    if period.isoformat() != text or period.day != 1:
        raise ValueError("Expected an ISO month-start date.")
    return period


def validate_export(payload):
    data_kind = payload.get("data_kind", "fred_acquisition")
    if data_kind not in ("fred_acquisition", "synthetic_demo"):
        raise ValueError("Unsupported dataset kind.")
    if payload.get("format_version") != 1 or payload.get("source_table") != GOLD_TABLE:
        raise ValueError("Unsupported Gold export.")
    for key in ("exported_at", "dbt_built_at"):
        utc_timestamp(payload[key])
    if not payload.get("dbt_invocation_id"):
        raise ValueError("Missing successful-build reference.")
    raw_rows = payload.get("rows")
    if not isinstance(raw_rows, list) or not raw_rows:
        raise ValueError("Export must contain observations.")
    if type(payload.get("row_count")) is not int or payload["row_count"] != len(raw_rows):
        raise ValueError("Export row count does not match its contents.")

    rows, seen, periods, producers = [], set(), {}, {}
    for original in raw_rows:
        if not isinstance(original, dict) or set(original) != set(COLUMNS):
            raise ValueError("Gold columns differ from the serving contract.")
        row = dict(original)
        series = row["series_id"]
        if row["provider"] != "FRED" or series not in SERIES:
            raise ValueError("Unknown provider or series.")
        if (row["unit"], row["seasonal_adjustment"]) != SERIES[series][1:]:
            raise ValueError("Unit or adjustment differs from the series contract.")
        if not isinstance(row["producer"], str) or not row["producer"]:
            raise ValueError("Missing producer.")
        if producers.setdefault(series, row["producer"]) != row["producer"]:
            raise ValueError("Producer metadata differs within one series.")
        if data_kind == "synthetic_demo" and not row["producer"].lower().startswith("synthetic"):
            raise ValueError("Demo rows must identify their synthetic producer.")
        period = month(row["observation_period"])
        key = (series, period)
        if key in seen:
            raise ValueError("Duplicate serving business key.")
        seen.add(key)
        periods.setdefault(series, set()).add(period)
        if row["previous_period"] is not None and month(row["previous_period"]) >= period:
            raise ValueError("Invalid previous period.")
        row["acquired_at"] = utc_timestamp(row["acquired_at"])
        if not row["capture_id"] or not row["response_sha256"]:
            raise ValueError("Missing acquisition provenance.")
        if row["row_status"] not in ("valid", "missing_value"):
            raise ValueError("Invalid Gold row status.")
        if (row["row_status"] == "valid") != (row["value"] is not None):
            raise ValueError("Value and quality status disagree.")
        for name in NUMERIC:
            value = row[name]
            if value is not None:
                if not isinstance(value, str):
                    raise ValueError("Decimal values must be JSON strings.")
                try:
                    number = Decimal(value)
                except InvalidOperation as error:
                    raise ValueError("Invalid decimal text.") from error
                if not number.is_finite():
                    raise ValueError("Non-finite numeric value.")
                row[name] = format(number, "f")
        rows.append(row)

    if set(periods) != set(SERIES):
        raise ValueError("All three agreed series are required.")
    common = periods["CPIAUCSL"]
    if any(values != common for values in periods.values()):
        raise ValueError("Series do not cover the same months.")
    first, last = min(common), max(common)
    month_count = (last.year - first.year) * 12 + last.month - first.month + 1
    if not 1 <= month_count <= 24 or len(common) != month_count:
        raise ValueError("Expected a complete window of at most 24 months.")
    return sorted(rows, key=lambda row: (row["series_id"], row["observation_period"]))


def publish_snapshot(export_file, destination=DEFAULT_DB):
    export_file, destination = Path(export_file), Path(destination).expanduser().resolve()
    body = export_file.read_bytes()
    payload = json.loads(body)
    rows = validate_export(payload)
    metadata = {
        "format_version": 1,
        "data_kind": payload.get("data_kind", "fred_acquisition"),
        "snapshot_id": uuid.uuid4().hex,
        "published_at": datetime.now(timezone.utc).isoformat(),
        "exported_at": utc_timestamp(payload["exported_at"]),
        "dbt_built_at": utc_timestamp(payload["dbt_built_at"]),
        "dbt_invocation_id": payload["dbt_invocation_id"],
        "source_table": GOLD_TABLE,
        "export_sha256": hashlib.sha256(body).hexdigest(),
        "row_count": len(rows),
        "series_ids": sorted(SERIES),
        "earliest_observation_period": min(row["observation_period"] for row in rows),
        "latest_observation_period": max(row["observation_period"] for row in rows),
        "latest_acquired_at": max(row["acquired_at"] for row in rows),
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".candidate-", suffix=".sqlite3", dir=destination.parent
    )
    os.close(descriptor)
    candidate = Path(temporary_name)
    try:
        connection = sqlite3.connect(candidate)
        try:
            with connection:
                # Decimal values stay TEXT; SQL NULL remains NULL.
                definitions = ", ".join(f"{name} TEXT" for name in COLUMNS)
                connection.execute(
                    f"CREATE TABLE observations ({definitions}, "
                    "PRIMARY KEY (series_id, observation_period))"
                )
                placeholders = ", ".join("?" for _ in COLUMNS)
                connection.executemany(
                    f"INSERT INTO observations VALUES ({placeholders})",
                    [tuple(row[name] for name in COLUMNS) for row in rows],
                )
                connection.execute("CREATE TABLE snapshot_metadata (document TEXT NOT NULL)")
                connection.execute("INSERT INTO snapshot_metadata VALUES (?)", (json.dumps(metadata),))
        finally:
            connection.close()
        # Finish the candidate before making it visible at the live pathname.
        with candidate.open("rb") as stream:
            os.fsync(stream.fileno())
        os.replace(candidate, destination)
    finally:
        if candidate.exists():
            candidate.unlink()
    return metadata