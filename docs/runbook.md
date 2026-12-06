# Runbook

## Start a connected run

Follow setup.md in a single prepared WSL terminal and keep the foreground Airflow launcher running. No schedule is configured. In the UI manually trigger economic_indicators_pipeline with start_date=2024-01-01, end_date=2025-12-31, reuse_batch blank/null, force_quality_failure=false.

Expected stages: acquire → upload → ingest → build → export → publish. The API may run separately with the default real serving path; unset any demo ECONOMIC_SERVING_DB override before starting it. Never point the real publisher at a synthetic demo file.

On a successful normal run, acquire saves three capture references; upload preserves nine immutable files; ingest submits three sequential notebook runs; build completes four models/four tests; export validates the current invocation and requested capture provenance; publish replaces the local file and prints its snapshot_id. Full history yields 72 current serving observations.

## Identifiers and evidence

Open the successful run's acquire task Logs, find Batch ID: and copy only the following 32 characters. That ID points to data/generated/pipeline/<id>/state.json. It is not the API snapshot_id, a capture ID, the Airflow manual__ run ID or a Databricks Job/run ID.

Airflow logs identify stages/remote runs and task durations. Per-run state holds capture references, remote run IDs and successful build/export gate references. Per-run dbt artifacts and JSON export remain ignored. Do not recreate them as a separate hand-maintained checklist. Serving metadata exposes publication version, row count, coverage and distinct timestamps.

## Safe retries and recovery

Upload, ingest and export have one bounded Airflow retry. Identical uploads are reused; differing bytes under the same immutable capture ID fail. Remote submission uses deterministic idempotency tokens, records run IDs and resumes the same run on a worker retry. A completed failed remote run requires a diagnosed fix and a new recovery DAG run; idempotent submission is not a remote repair operation.

A failure after acquisition need not refetch. Reuse a batch only when all three successful capture references exist and dates match. Trigger a new run with reuse_batch set to the original batch and force_quality_failure=false. Do not change parameters under an existing run ID. An interrupted acquire task may resume its saved references and recover a finished fetch before calling the provider again.

For the deliberate quality-gate exercise, first record the current API snapshot_id, then trigger a new same-date/same-reuse-batch run with force_quality_failure=true. Expect acquire/upload/ingest success, build failing exactly assert_pipeline_release_gate, and export/publish upstream_failed. API publication must remain unchanged. Trigger another new run with the same original batch and false; expect all tasks success and a different snapshot_id. Do not mistake a missing batch/authentication error for the intended quality failure.

## Bounded backfill

Trigger a new normal run for 2025-01-01 through 2025-03-31, reuse_batch blank, failure false. Expect three observations per series, nine retained new Bronze fetch rows, 72 total serving rows and unchanged observations outside the window. Latest acquisition wins only affected periods. Retention still permits at most 24 total serving months; expansion/sliding history requires an explicit design change.

## Failure diagnosis

- Missing .env/session values: prepare the correct launcher terminal; restarting your own launcher is needed to change inherited worker values. Do not add secrets to Params.
- FileNotFoundError for a reuse state.json: supplied ID is not an existing local Batch ID; retrieve the original acquire log value. Do not fabricate state files.
- Invalid auth token from Airflow reporting after a subprocess exits 0: inspect the API-server Failed to validate JWT exception. Preserve successful captures; do not assume the FRED key failed, rotate secrets or disable validation. Time synchronization/signing consistency are hypotheses until exact exception supports a fix.
- Cloud task timeout: inspect the logged run ID, requested cancellation and final remote state before a recovery. Cancelling a local task or stopping Airflow does not guarantee remote termination.
- Free Edition quota: preserve state and wait for reset; do not provision paid replacement resources.
- Build/export rejection: inspect this run's test/artifact/provenance error. Never copy an older successful artifact to bypass publication gating.
- API 503: check selected serving path and existing file; do not create an empty live database. API requests do not need a running warehouse.

## Stop and limits

After tasks finish, Ctrl+C the API and Airflow in their original terminals. Clear the session FRED_API_KEY. No recurring trigger should be configured. This is a single-publisher local workflow: no concurrent manual writers, distributed lock, guaranteed uptime/latency, full vintage archive or production credential lifecycle. A recent publication time describes the pipeline, not the economic period's recency.