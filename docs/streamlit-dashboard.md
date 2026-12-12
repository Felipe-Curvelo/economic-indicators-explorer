# Streamlit dashboard

This is a presentation extension of the released Economic Indicators Explorer. It does not move acquisition, correction selection or economic calculations into the UI. Existing Gold measures are displayed through a consumer snapshot contract.

## Run locally

Use a separate Python 3.12 dashboard environment; keep application/dbt/Airflow environments unchanged. For first-time setup, from the repository root:

```bash
python3.12 -m venv "$HOME/.venvs/economic-indicators-dashboard"
source "$HOME/.venvs/economic-indicators-dashboard/bin/activate"
python -m pip install -r dashboard/requirements.txt pytest==9.2.0
```

For an existing installation, only activate the environment and launch from the repository root:

```bash
source "$HOME/.venvs/economic-indicators-dashboard/bin/activate"
python -m streamlit run dashboard/app.py
```

Open http://localhost:8501. Stop with Ctrl+C.

The default Published snapshot reads dashboard/data/published.json, as selected in dashboard/settings.json. It contains 72 real historical FRED observations for CPIAUCSL, UNRATE and FEDFUNDS covering January 2024–December 2025, exported for the dashboard on December 12, 2026. The export date does not make the economic observations current. See [Attribution](attribution.md) for producers and source terms.

For invented data instead, run `python -m tools.make_dashboard_demo` and change `bundle_file` to `demo.json` in dashboard/settings.json. That mode explicitly labels its 72 invented observations. The original nine-row release fixture remains unchanged. Select a reference-month range to change the view; prior-month metrics retain their Gold definition outside the displayed range. Missing comparisons remain unavailable and missing values remain gaps.

## Real local API data

Start the existing FastAPI app separately in its application environment. In the dashboard terminal, set ECONOMIC_DASHBOARD_API_URL=http://127.0.0.1:8000 before starting Streamlit. Then select Local API in the sidebar. The loader retrieves discovery/status/three observation responses, confirms they share a snapshot ID and caches the complete bundle for at most 60 seconds. Refresh data clears that cache. It does not contact FRED, run Databricks or start the pipeline.

If the API is unavailable or the snapshot changes mid-load, the app reports the problem. It never silently replaces real data with invented observations.

## Public hosting

Live app: [https://economic-indicators-explorer-fco122026.streamlit.app/](https://economic-indicators-explorer-fco122026.streamlit.app/). Verified on December 12, 2026 in a fresh browser without signing in. The real historical snapshot, all three cards and four charts rendered; month filtering and Refresh data worked. Desktop and mobile layouts were inspected, with no dashboard exceptions or mobile horizontal overflow. This is an observed functional check, not an availability guarantee.

Streamlit Community Cloud cannot reach the operator's localhost API. The hosted app reads a deliberately selected bundled presentation snapshot. dashboard/settings.json chooses demo.json or published.json. No FRED/Databricks credentials or runtime SQLite files are needed on the host.

The demo can be published as an invented example. For a real historical presentation snapshot, first explicitly approve the data-distribution/terms decision and retain producer/FRED attribution. Then use tools/export_dashboard_snapshot.py --confirm-public-data while the real local API is running. The exporter copies only presentation fields, removes internal paths/capture references, preserves existing values and records dashboard export time. Raw responses, credentials and operational databases remain excluded. Publishing a new real snapshot is an explicit versioned data update, not an automatic consequence of a viewer refreshing a chart.

Deploy GitHub Felipe-Curvelo/economic-indicators-explorer, branch main, entrypoint dashboard/app.py, Python 3.12. dashboard/requirements.txt sits beside the entrypoint. The verified app URL is linked from README. Future updates to main can redeploy the hosted app.

## Validation and limits

Application tests remain in the application environment; the optional dashboard test module skips when Streamlit is absent. Run dashboard tests in the dashboard environment. Run the focused suite once after a dashboard change:

```bash
python -m pytest tests/test_dashboard.py -q
```

Nine checks cover consumer contracts, complete/mixed API snapshots, failure reporting, filter semantics, sanitized export and interface rendering. The UI test injects the invented fixture independently of dashboard/settings.json, so the public real-data selection remains unchanged during tests. These checks do not replace the accepted real pipeline integration or prove an unperformed cloud deployment.

No official source-publication time is invented, no forecast/causality is inferred and no uptime/data-recency SLA is claimed. The selected observation window is historical. Streamlit is the first visualization version; Tableau follows as a separate learning milestone using the same serving/measure contract.
