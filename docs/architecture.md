# Architecture and decisions

```mermaid
flowchart LR
  F[FRED API] --> A[Local acquisition: raw capture bundles]
  A --> V[Databricks Volume: immutable capture files]
  V --> B[Bronze Delta: every fetch observation]
  B --> S[dbt Silver: typed current observations]
  S --> G[dbt Gold: monthly changes and latest]
  G --> E[Run-scoped JSON export]
  E --> P[Validate and build SQLite candidate]
  P --> L[Replace local live snapshot]
  L --> API[FastAPI read-only requests]
  AF[Local Airflow manual DAG] -. coordinates .-> A
  AF -. coordinates .-> B
  AF -. coordinates .-> G
  AF -. gates publication .-> P
```

## Boundaries

- Python/HTTPX owns FRED acquisition and raw request/response/manifest preservation. FRED traffic runs locally rather than depending on cloud outbound-domain support.
- The four-cell serverless notebook validates immutable uploaded bundles and inserts missing capture-position keys into Bronze. It does not duplicate dbt transformations.
- dbt owns types, quality status, deterministic acquisition-based current selection and analytical metrics. A failed build blocks the downstream export/publication tasks.
- Airflow owns dependencies with schedule=None, catchup=False and max_active_runs=1. The Databricks notebook job is unscheduled. Three capture ingestions run sequentially.
- The export binds a successful run-scoped build to intended capture provenance. Publication validates the export and replaces the SQLite pathname only after a candidate is complete.
- FastAPI opens a read-only immutable SQLite connection per request. It neither fetches FRED nor queries Databricks per consumer request.

## Why this serving store

JSON is transport; SQLite provides filtering and business-key constraints using Python's standard library without another database service. Native Linux storage supports the tested single-publisher file replacement/old-reader behavior. This is not multiwriter coordination, distributed deployment or a guarantee against power-loss loss of metadata.

## Limits

At most 24 total serving months, one user/workspace, existing small Free Edition warehouse, serverless notebook task, separate pinned environments and private user OAuth. A subset backfill updates months already inside the retained history. Sliding retention, historical vintages, additional providers and forecasting are outside this release. Do not overlap manual writers with the DAG; max_active_runs limits this DAG, not every possible writer.