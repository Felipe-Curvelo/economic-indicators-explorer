{{ config(materialized='view', schema='gold', tags=['gold']) }}

SELECT *
FROM {{ ref('gold_fred_monthly_changes') }}
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY provider, series_id ORDER BY observation_period DESC
) = 1