from contextlib import contextmanager
from datetime import date
from pathlib import Path
import json
import os
import sqlite3
from fastapi import FastAPI, HTTPException
from economic_api.snapshot import DEFAULT_DB, SERIES


@contextmanager
def open_snapshot(path):
    connection = None
    try:
        uri = Path(path).expanduser().resolve().as_uri() + "?mode=ro&immutable=1"
        connection = sqlite3.connect(uri, uri=True)
        connection.row_factory = sqlite3.Row
        yield connection
    except (sqlite3.Error, ValueError) as error:
        raise HTTPException(status_code=503, detail="Serving snapshot unavailable.") from error
    finally:
        if connection is not None:
            connection.close()


def snapshot_metadata(connection):
    row = connection.execute("SELECT document FROM snapshot_metadata").fetchone()
    if row is None:
        raise ValueError("Snapshot metadata is missing.")
    metadata = json.loads(row["document"])
    if metadata.get("format_version") != 1:
        raise ValueError("Unsupported snapshot.")
    return metadata


def create_app(db_path=None):
    path = Path(db_path or os.environ.get("ECONOMIC_SERVING_DB", str(DEFAULT_DB)))
    api = FastAPI(
        title="Economic Indicators Explorer", version="0.1.0",
        description=(
            "This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis. "
            "See https://fred.stlouisfed.org/docs/api/terms_of_use.html. "
            "Users of the connected application agree to be bound by those terms. "
            "Check /data-status data_kind: synthetic_demo contains invented observations."
        ),
    )

    @api.get("/indicators")
    def indicators():
        with open_snapshot(path) as connection:
            metadata = snapshot_metadata(connection)
            rows = connection.execute("""
                SELECT series_id, unit, seasonal_adjustment, producer,
                       MIN(observation_period) AS first_period,
                       MAX(observation_period) AS last_period,
                       MAX(acquired_at) AS last_acquired_at
                FROM observations
                GROUP BY series_id, unit, seasonal_adjustment, producer
                ORDER BY series_id
            """).fetchall()
            items = [
                {**dict(row), "name": SERIES[row["series_id"]][0],
                 "frequency": "monthly",
                 "unit_detail": "1982-1984=100" if row["series_id"] == "CPIAUCSL" else "percent",
                 "source_url": "https://fred.stlouisfed.org/series/" + row["series_id"]}
                for row in rows
            ]
            return {"snapshot_id": metadata["snapshot_id"], "indicators": items}

    @api.get("/indicators/{series_id}/observations")
    def observations(series_id: str, start: date | None = None, end: date | None = None):
        if series_id not in SERIES:
            raise HTTPException(status_code=404, detail="Unknown indicator.")
        if start and end and start > end:
            raise HTTPException(status_code=422, detail="start must not be after end.")
        clauses, parameters = ["series_id = ?"], [series_id]
        if start:
            clauses.append("observation_period >= ?")
            parameters.append(start.isoformat())
        if end:
            clauses.append("observation_period <= ?")
            parameters.append(end.isoformat())
        with open_snapshot(path) as connection:
            metadata = snapshot_metadata(connection)
            # Internal volume paths stay in SQLite, not in consumer responses.
            rows = connection.execute("""
                SELECT observation_period, value, unit, seasonal_adjustment,
                       previous_period, previous_value, change_index_points,
                       change_percent, change_percentage_points, row_status,
                       acquired_at, capture_id, response_sha256
                FROM observations WHERE """ + " AND ".join(clauses) +
                " ORDER BY observation_period", parameters,
            ).fetchall()
            return {"snapshot_id": metadata["snapshot_id"], "provider": "FRED",
                    "series_id": series_id, "count": len(rows),
                    "observations": [dict(row) for row in rows]}

    @api.get("/data-status")
    def data_status():
        with open_snapshot(path) as connection:
            metadata = snapshot_metadata(connection)
            return {"status": "ready", **metadata,
                    "data_kind": metadata.get("data_kind", "fred_acquisition"),
                    "source_publication_at": None}

    return api


app = create_app()