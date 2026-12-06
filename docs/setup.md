# Setup: offline demo and connected workflow

Run from the repository root in Ubuntu 24.04/WSL, Linux x86-64, Python 3.12. The tested workstation uses Python 3.12.3 and separate application/dbt/Airflow environments. This document is the setup route for a new reader; an already prepared workstation reuses its environments and does not reinstall them to repeat accepted evidence.

## Offline application environment

For a new environment only:

```bash
python3.12 -m venv "$HOME/.venvs/economic-indicators-explorer"
"$HOME/.venvs/economic-indicators-explorer/bin/python" -m pip install --require-hashes -r requirements/locks/application-linux-py312.txt
```

For both a prepared workstation and a new environment:

```bash
source "$HOME/.venvs/economic-indicators-explorer/bin/activate"
python -m pytest tests -q
python -m tools.run_demo --output "$PWD/.runtime/demo.sqlite3"
ECONOMIC_SERVING_DB="$PWD/.runtime/demo.sqlite3" python -m uvicorn economic_api.main:app --host 127.0.0.1 --port 8000
```

Open http://localhost:8000/docs, discover the three indicators and request January–March 2025. The invented fixture has nine rows; /data-status identifies synthetic_demo. No FRED/Databricks account or request is involved. Stop Uvicorn with Ctrl+C. Keep the checkout on native Linux storage for this candidate replacement demo. No live real-data file is changed.

## Connected route: prerequisites

This route needs your own FRED application key, Databricks Free Edition account and permissions to create the named schemas, managed Volume, table and serverless notebook job. Use the existing small SQL warehouse; no paid resource, classic cluster or recurring schedule is needed. Do not run study and release-candidate writers simultaneously.

New environments only:

```bash
python3.12 -m venv "$HOME/.venvs/economic-indicators-dbt"
"$HOME/.venvs/economic-indicators-dbt/bin/python" -m pip install --require-hashes -r requirements/locks/dbt-linux-py312.txt
python3.12 -m venv "$HOME/.venvs/economic-indicators-airflow"
"$HOME/.venvs/economic-indicators-airflow/bin/python" -m pip install --require-hashes -r requirements/locks/airflow-linux-py312.txt
```

Install Databricks CLI 1.26.0 from its [official release page](https://github.com/databricks/cli/releases/tag/v1.26.0), using its Linux x86-64 asset and published checksum. The runtime expects the verified executable at `~/.local/share/economic-indicators/databricks-cli/1.26.0/databricks`. Existing prepared workstations already have it; do not download another version or upgrade the pinned environments merely to follow this document.

In one WSL session that will later start Airflow:

```bash
source "$HOME/.venvs/economic-indicators-explorer/bin/activate"
export PATH="$HOME/.local/share/economic-indicators/databricks-cli/1.26.0:$PATH"
umask 077
set +x
read -r -s -p 'FRED application API key: ' FRED_API_KEY
printf '\n'
export FRED_API_KEY
read -r -p 'Existing Server hostname without https://: ' ECONOMIC_DBT_HOST
read -r -p 'Existing SQL warehouse HTTP path: ' ECONOMIC_DBT_HTTP_PATH
export ECONOMIC_DBT_HOST ECONOMIC_DBT_HTTP_PATH
```

For a new/expired CLI login only:

```bash
export BROWSER='"/mnt/c/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe" %s &'
databricks auth login --host "https://$ECONOMIC_DBT_HOST" --profile ECONOMIC_INDICATORS
```

BROWSER above is the tested Windows/WSL browser path; Linux-only users use their working browser command. Never paste an old OAuth URL or store tokens in this repository. The launcher/runner use the private named profile. A task-time token is passed through environment to child dbt, with a temporary private profile; do not put a PAT in the sample YAML.

Create the private dbt file only if absent; never replace a previously working profile:

```bash
mkdir -p "$HOME/.config/economic-indicators/dbt"
if [ ! -e "$HOME/.config/economic-indicators/dbt/profiles.yml" ]; then
  install -m 600 config/dbt/profiles.example.yml "$HOME/.config/economic-indicators/dbt/profiles.yml"
fi
```

The private file must contain economic_indicators.outputs.analytics with schema economic_indicators, catalog workspace and the supplied host/http_path. dbt's default custom-schema suffix produces economic_indicators_silver and economic_indicators_gold. Existing study dev targets may remain; the pipeline selects analytics explicitly.

## Workspace objects and job

1. In the Databricks SQL editor, execute `sql/bronze/001_namespace.sql`, then `sql/bronze/002_fred_observation_fetches.sql`. These create the namespace/managed Volume and insert-only Bronze target if absent.
2. Upload the already clean job notebook:

```bash
databricks workspace mkdirs /Shared/economic-indicators --profile ECONOMIC_INDICATORS
databricks workspace import /Shared/economic-indicators/ingest_fred_job --format JUPYTER --file notebooks/bronze/ingest_fred_job.ipynb --overwrite --profile ECONOMIC_INDICATORS
```

3. Create or deliberately reuse one unscheduled job named economic-indicators-bronze-ingest. One Notebook task with key ingest_capture points to that workspace notebook. Serverless/default environment, no libraries, task timeout 900 seconds, task retries 0, job maximum concurrent runs 1. Task parameter capture_dir has an empty default; do not add an overriding job-level parameter. The runner supplies it per capture. Do not run the job manually with empty input.
4. Enter its numeric Job ID in the same prepared terminal:

```bash
read -r -p 'Bronze ingestion Job ID: ' ECONOMIC_INGEST_JOB_ID
export ECONOMIC_INGEST_JOB_ID
export AIRFLOW__CORE__DAG_RUN_CONF_OVERRIDES_PARAMS=True
export AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=True
python tools/start_airflow_study.py
```

Standalone binds 127.0.0.1:8080 and reuses private runtime `~/.local/state/economic-indicators-airflow`. Stop your own earlier study/candidate launcher before using another checkout; the runtime is deliberately single-user, not two independent schedulers. The launcher supplies the Airflow bin directory to child PATH even when application Python is active. Use the generated local admin credentials, not a GitHub/Databricks password; preserve them privately.

Open http://localhost:8080, clear paused-DAG filters, find economic_indicators_pipeline and unpause when ready for the manual run. Follow [runbook](runbook.md). Airflow must start from the prepared terminal to inherit session values. A fresh terminal needs activation/values again; this project does not load .env automatically.

## Reproducibility claims

Offline clone tests/demo prove the packaged code works without the study tree or cloud account. Earlier connected integration evidence is separate. Document whether a new reader actually performed the connected route; do not claim a fresh account/cloud deployment was verified from offline tests alone. A stopped API or scheduler is not a failure of a documented manually started local service.