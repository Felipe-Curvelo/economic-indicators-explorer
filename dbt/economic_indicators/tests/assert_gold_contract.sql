{{ config(tags=['gold']) }}

WITH silver_keys AS (
    SELECT provider, series_id, observation_period
    FROM {{ ref('silver_fred_observations') }}
),
gold_keys AS (
    SELECT provider, series_id, observation_period
    FROM {{ ref('gold_fred_monthly_changes') }}
),
missing AS (SELECT * FROM silver_keys EXCEPT ALL SELECT * FROM gold_keys),
extra AS (SELECT * FROM gold_keys EXCEPT ALL SELECT * FROM silver_keys),
metric_issues AS (
    -- Independent prior-month JOIN checks the LAG-based model's results.
    SELECT 'invalid_metric' AS issue, g.provider, g.series_id, g.observation_period
    FROM {{ ref('gold_fred_monthly_changes') }} AS g
    LEFT JOIN {{ ref('silver_fred_observations') }} AS p
      ON g.provider = p.provider AND g.series_id = p.series_id
     AND p.observation_period = ADD_MONTHS(g.observation_period, -1)
    WHERE NOT (g.change_index_points <=> CAST(
        CASE WHEN g.series_id = 'CPIAUCSL' AND g.value IS NOT NULL AND p.value IS NOT NULL
             THEN g.value - p.value END AS DECIMAL(18, 6)))
       OR NOT (g.change_percent <=> CAST(
        CASE WHEN g.series_id = 'CPIAUCSL' AND g.value IS NOT NULL
                  AND p.value IS NOT NULL AND p.value <> 0
             THEN (g.value / p.value - 1) * 100 END AS DECIMAL(18, 6)))
       OR NOT (g.change_percentage_points <=> CAST(
        CASE WHEN g.series_id IN ('UNRATE', 'FEDFUNDS')
                  AND g.value IS NOT NULL AND p.value IS NOT NULL
             THEN g.value - p.value END AS DECIMAL(18, 6)))
)
SELECT 'missing_gold_row' AS issue, * FROM missing
UNION ALL SELECT 'extra_gold_row' AS issue, * FROM extra
UNION ALL SELECT * FROM metric_issues