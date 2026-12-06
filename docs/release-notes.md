# v0.1.0 — release candidate

Status: local candidate; not a published release until repository/tag/release actions are explicitly completed.

Includes bounded FRED acquisition, immutable Volume/Bronze capture ingestion, deterministic Silver current rows, Gold monthly metrics, validated SQLite publication, read-only FastAPI and a manual six-stage Airflow DAG. The offline demo contains invented observations and needs no external account.

Practical evidence accepted 2026-12-06: full connected run, deliberately failing dbt gate blocking publication, same-capture successful recovery and January–March 2025 backfill while retaining 72 historical serving rows. Forty earlier offline cases passed across acquisition, serving/API and orchestration; the release adds two demo-label cases. Record actual candidate test/clone results before changing this document to release status.

Limitations: single-publisher local Linux runtime, user OAuth renewal, Free Edition fair-use quotas, 24-month total serving window, no real datasets shipped, no recurring schedule, no public hosting, no production availability/latency SLA. Historical clock/JWT issue had an unconfirmed root cause; subsequent successful runs do not prove that cause or guarantee it cannot recur. API and Airflow are explicitly started/stopped by the operator.

Before publication record the reviewed commit, selected license, repository owner/name/visibility and authorized tag/release. Final independent assessment remains pending and this release does not claim certification or independent mastery.