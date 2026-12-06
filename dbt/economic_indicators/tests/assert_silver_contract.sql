{{ config(tags=['silver']) }}

WITH source_issues AS (
    SELECT 'invalid_source_row' AS issue, provider, series_id, observation_period
    FROM {{ ref('stg_fred_observations') }}
    WHERE row_status NOT IN ('valid', 'missing_value')
),
duplicate_keys AS (
    SELECT 'duplicate_current_key' AS issue, provider, series_id, observation_period
    FROM {{ ref('silver_fred_observations') }}
    GROUP BY provider, series_id, observation_period
    HAVING COUNT(*) > 1
),
value_issues AS (
    SELECT 'invalid_current_row' AS issue, provider, series_id, observation_period
    FROM {{ ref('silver_fred_observations') }}
    WHERE provider IS NULL OR series_id IS NULL OR observation_period IS NULL
       OR row_status NOT IN ('valid', 'missing_value')
       OR (row_status = 'valid' AND value IS NULL)
       OR (row_status = 'missing_value' AND value IS NOT NULL)
)
SELECT * FROM source_issues
UNION ALL SELECT * FROM duplicate_keys
UNION ALL SELECT * FROM value_issues