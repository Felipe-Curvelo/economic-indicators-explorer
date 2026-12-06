# Data contract

## Native monthly series

| Series | Producer | Unit | Adjustment |
| --- | --- | --- | --- |
| CPIAUCSL | U.S. Bureau of Labor Statistics | index_points, 1982-1984=100 | seasonally_adjusted |
| UNRATE | U.S. Bureau of Labor Statistics | percent | seasonally_adjusted |
| FEDFUNDS | Board of Governors of the Federal Reserve System | percent; monthly average of daily figures | not_seasonally_adjusted |

Provider FRED API v1, native units (`units=lin`), ascending dates, complete responses only. Connected demonstration covers January 2024 through December 2025; this is historical coverage, not a current-economy claim. Requests use full calendar months and at most 24 months.

## Grain and revisions

Bronze grain is provider/capture_id/observation_index, retaining every successful acquisition. Source date/value/realtime strings and file/hash provenance are preserved. Same-capture rerun adds no positions; a different capture is retained even if values match.

Silver business key is provider/series_id/observation_period. The latest acquired capture wins, ties by capture_id descending then observation_index descending. A latest missing value remains missing; an older numeric value is not silently substituted. Invalid staged values fail quality. This is a current-state revision policy, not a complete source-vintage warehouse.

Gold has one row per current monthly observation and a separate latest view. CPI change_index_points is value minus previous calendar month's value; change_percent is `(value/previous_value - 1)*100`. UNRATE/FEDFUNDS use change_percentage_points. First observation, missing current/prior values, calendar gap and zero CPI denominator yield the relevant NULL metric. Decimals are DECIMAL(18,6) in Gold and strings in JSON/SQLite/API; missing is NULL, never zero.

## Dates and versions

Observation period is the reference month, not publication time. acquired_at is capture completion. dbt_built_at comes from successful dbt artifact metadata; exported_at and published_at describe subsequent operations. source_publication_at is unknown/NULL; source realtime fields are not precise release timestamps. Wall-clock timestamps are observations, not a substitute for logical stage ordering or a performance SLA.

Batch ID identifies the local Airflow run's capture/build references. capture_id identifies one fetch. snapshot_id identifies one SQLite publication. They are not interchangeable; reuse_batch requires an existing original Batch ID.

## API behavior

Discovery returns three series with producer/unit/frequency/coverage. History accepts inclusive optional start/end dates and returns ordered observations, provenance and snapshot_id; a valid out-of-range window returns zero observations. Unknown series: 404. Invalid date/reversed range: 422. Unavailable snapshot: 503. Internal Volume paths remain outside consumer observation responses.

The invented nine-row demo explicitly publishes data_kind=synthetic_demo. Connected publications use fred_acquisition; older connected snapshots may predate this metadata field. Demo numbers must not be described as official FRED observations.