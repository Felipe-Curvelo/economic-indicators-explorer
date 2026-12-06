# Economic Indicators Explorer

A small economic-data product built with Databricks Free Edition, dbt, Airflow and FastAPI. Three native monthly FRED series flow through Bronze/Silver/Gold into a validated local SQLite snapshot. API requests read that snapshot without querying Databricks.

This is a tutor-assisted portfolio study project. Real cloud integration, quality-gated failure/recovery and bounded backfill were demonstrated. Repository release and final independent ownership assessment are separate milestones; no production availability claim is made.

## Quick demo: no accounts or cloud calls

Use Linux/WSL and Python 3.12. From this repository's root, with the application environment installed:

```bash
python -m tools.run_demo --output "$PWD/.runtime/demo.sqlite3"
ECONOMIC_SERVING_DB="$PWD/.runtime/demo.sqlite3" python -m uvicorn economic_api.main:app --host 127.0.0.1 --port 8000
```

Open http://localhost:8000/docs. The fixture contains nine invented observations, not official FRED data. `/data-status` identifies `data_kind=synthetic_demo`; source publication time is unknown. Stop the server with Ctrl+C. The demo does not modify the live real-data `current.sqlite3` file.

## Two reproducibility routes

- [Setup](docs/setup.md): install pinned dependencies on a new Linux/WSL environment, or reuse the existing prepared environments. Offline tests/demo need no account. The connected route requires your own FRED application key, Databricks Free Edition account, CLI OAuth, Volume, notebook job and SQL warehouse.
- [Architecture](docs/architecture.md): boundaries, medallion layers, environment choices and publication tradeoffs.
- [Data contract](docs/data-contract.md): series, units, dates, corrections, missing values and API behavior.
- [Runbook](docs/runbook.md): manual run, bounded backfill, failure/recovery and limits.
- [Attribution](docs/attribution.md): producers, FRED terms, synthetic fixtures and assistance.
- [Release notes](docs/release-notes.md): verified scope and known limits.

## API

- `GET /indicators`: names, producers, units, frequency and coverage.
- `GET /indicators/{series_id}/observations?start=2025-01-01&end=2025-03-01`: inclusive date filtering; decimal values returned as strings.
- `GET /data-status`: serving version, data coverage and operational timestamps. A recent publication does not imply recent economic observations.

We use FRED's API; no source organization endorses this study project. The API documentation displays the required FRED notice. See the [FRED API terms](https://fred.stlouisfed.org/docs/api/terms_of_use.html) and [service terms](https://fred.stlouisfed.org/legal/). Users of the connected application agree to be bound by the FRED API terms. This repository distributes code and invented fixtures, not downloaded FRED datasets or third-party documentation.

## Validation

```bash
python -m pytest tests -q
```

Offline tests supplement the previously demonstrated real Databricks/dbt/Airflow path. They do not prove credentials, current quotas or a newly provisioned cloud environment. No recurring schedule is enabled. Code licensing is determined by the root LICENSE file when included; it does not license external data, trademarks or dependencies.