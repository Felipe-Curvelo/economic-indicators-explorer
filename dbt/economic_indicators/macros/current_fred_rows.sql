{% macro current_fred_rows(input_relation) %}
WITH ranked AS (
    SELECT *,
        ROW_NUMBER() OVER (
            PARTITION BY provider, series_id, observation_period
            ORDER BY acquired_at DESC, capture_id DESC, observation_index DESC
        ) AS capture_rank
    FROM {{ input_relation }}
    WHERE provider = 'FRED'
      AND observation_period IS NOT NULL
      AND acquired_at IS NOT NULL
)
SELECT
    provider, series_id, observation_period, value,
    unit, seasonal_adjustment, producer,
    acquired_at, capture_id, row_status, response_sha256, response_path
FROM ranked
WHERE capture_rank = 1
{% endmacro %}