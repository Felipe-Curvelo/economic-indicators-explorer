{{ config(materialized='table', schema='gold', tags=['gold']) }}

WITH previous AS (
    SELECT *,
        LAG(observation_period) OVER (
            PARTITION BY provider, series_id ORDER BY observation_period
        ) AS previous_period,
        LAG(value) OVER (
            PARTITION BY provider, series_id ORDER BY observation_period
        ) AS previous_value
    FROM {{ ref('silver_fred_observations') }}
),
ready AS (
    SELECT *,
        previous_period = ADD_MONTHS(observation_period, -1)
        AND value IS NOT NULL AND previous_value IS NOT NULL AS comparable_months
    FROM previous
)
SELECT
    provider, series_id, observation_period, value,
    unit, seasonal_adjustment, producer, acquired_at, capture_id, row_status,
    response_sha256, response_path, previous_period, previous_value,
    CAST(CASE WHEN comparable_months AND series_id = 'CPIAUCSL'
         THEN value - previous_value END AS DECIMAL(18, 6)) AS change_index_points,
    CAST(CASE WHEN comparable_months AND series_id = 'CPIAUCSL'
         AND previous_value <> 0
         THEN (value / previous_value - 1) * 100
         END AS DECIMAL(18, 6)) AS change_percent,
    CAST(CASE WHEN comparable_months AND series_id IN ('UNRATE', 'FEDFUNDS')
         THEN value - previous_value END AS DECIMAL(18, 6)) AS change_percentage_points
FROM ready