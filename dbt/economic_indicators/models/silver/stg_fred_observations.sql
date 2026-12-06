{{ config(materialized='view', schema='silver', tags=['silver']) }}

WITH series_metadata AS (
    SELECT * FROM VALUES
      ('CPIAUCSL', 'index_points', 'seasonally_adjusted',
       'U.S. Bureau of Labor Statistics'),
      ('UNRATE', 'percent', 'seasonally_adjusted',
       'U.S. Bureau of Labor Statistics'),
      ('FEDFUNDS', 'percent', 'not_seasonally_adjusted',
       'Board of Governors of the Federal Reserve System')
    AS m(series_id, unit, seasonal_adjustment, producer)
),
typed AS (
    SELECT
        b.provider, b.series_id, b.capture_id, b.observation_index,
        b.raw_date, b.raw_value,
        TRY_CAST(b.raw_date AS DATE) AS observation_period,
        TRY_CAST(TRIM(b.raw_value) AS DECIMAL(18, 6)) AS value,
        TRY_CAST(b.captured_at AS TIMESTAMP) AS acquired_at,
        m.unit, m.seasonal_adjustment, m.producer,
        b.response_sha256, b.response_path
    FROM {{ source('fred_bronze', 'fred_observation_fetches') }} AS b
    LEFT JOIN series_metadata AS m ON b.series_id = m.series_id
)
SELECT *,
    CASE
        WHEN provider IS NULL OR provider <> 'FRED' THEN 'unknown_provider'
        WHEN unit IS NULL THEN 'unknown_series'
        WHEN observation_period IS NULL
          OR raw_date <> DATE_FORMAT(observation_period, 'yyyy-MM-dd')
          OR DAY(observation_period) <> 1 THEN 'invalid_period'
        WHEN acquired_at IS NULL THEN 'invalid_acquired_at'
        WHEN capture_id IS NULL OR NOT (capture_id RLIKE '^[a-f0-9]{32}$')
          OR observation_index IS NULL OR observation_index < 0 THEN 'invalid_identity'
        WHEN raw_value IS NULL OR TRIM(raw_value) IN ('', '.') THEN 'missing_value'
        WHEN value IS NULL THEN 'invalid_value'
        ELSE 'valid'
    END AS row_status
FROM typed