# v0.2.0 — Streamlit dashboard

- Added a Streamlit dashboard with three indicator cards, four charts, reference-month filters and snapshot details.
- Included a sanitized historical FRED presentation snapshot: 72 observations for CPIAUCSL, UNRATE and FEDFUNDS, January 2024–December 2025. Producer attribution and source terms are in attribution.md.
- Retained separate invented fixtures and optional local FastAPI mode; failed API loads do not fall back to invented data.
- Focused dashboard validation: 9 tests passed. Local desktop/mobile rendering and real-data filtering were reviewed.
- Live Streamlit app: https://economic-indicators-explorer-fco122026.streamlit.app/
- Hosted verification on December 12, 2026: public access without login, three cards/four charts, month filtering, Refresh data, attribution and snapshot details; desktop/mobile reviewed with no dashboard application exceptions or mobile horizontal overflow.
- Dashboard dependencies use a separate environment. Public mode uses the bundled historical snapshot and needs no workstation API or source credentials.
- The existing v0.1.0 tag remains unchanged. Tableau and the independent ownership assessment remain pending.
- Historical coverage is January 2024–December 2025; no forecast, automatic source refresh or production availability guarantee is claimed.

# v0.1.0 — Economic Indicators Explorer

Initial code-only release of the data engineering project.

## Included

- Bounded FRED acquisition with preserved request/response/manifest provenance.
- Databricks Free Edition immutable Volume and Bronze capture ingestion.
- dbt Silver current-state revision policy and Gold monthly analytical models.
- Validated SQLite snapshot publication and read-only FastAPI endpoints.
- Manual Airflow orchestration, blocked publication on failed quality tests, same-capture recovery and bounded backfill.
- Account-free demo with nine invented observations explicitly labelled synthetic_demo.
- Public setup, architecture, data contract, runbook, attribution and configuration templates.

## Verified release evidence

- Reviewed implementation baseline: b7aeeda21cceeeb8c7577821ae3ca830586b069e.
- Clean local clone: 42 offline tests passed with the existing pinned Python 3.12 application environment.
- Saved nine-row synthetic demo, API status/history and OpenAPI source notice verified; real serving data unchanged.
- Earlier real connected run, deliberate quality-test failure/recovery and three-month backfill accepted on 2026-12-06. Backfill retained 72 total current observations and preserved all 63 observations outside its window.
- This final documentation commit records the observed evidence; implementation/tests are unchanged from the reviewed baseline. No new cloud run or fresh-machine installation is claimed.

## Distribution and license

MIT applies to original project work and invented fixtures. External datasets, trademarks and dependencies remain under their respective terms/licenses. No downloaded FRED responses, real serving databases, private study records, notebook outputs or account credentials are shipped. Producer/FRED attribution and terms are documented.

## Limits and ownership

Single-publisher local Linux/WSL runtime; user OAuth renewal; Free Edition fair-use quotas; at most 24 total serving months; no recurring schedule, public hosting or production availability/latency SLA. A historical Airflow JWT issue had an unconfirmed root cause; subsequent successful runs do not establish that cause or promise it cannot recur.

The final independent ownership assessment remains pending; this release does not claim certification or independent mastery.
