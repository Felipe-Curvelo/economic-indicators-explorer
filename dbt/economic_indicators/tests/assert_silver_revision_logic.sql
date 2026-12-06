{{ config(tags=['silver']) }}

-- Synthetic inputs exercise the SAME selector used by the Silver model.
WITH fixture AS (
    SELECT
        'FRED' AS provider, 'CPIAUCSL' AS series_id,
        observation_period, CAST(value AS DECIMAL(18, 6)) AS value,
        'index_points' AS unit, 'seasonally_adjusted' AS seasonal_adjustment,
        'synthetic producer' AS producer, acquired_at, capture_id,
        0 AS observation_index, row_status,
        'synthetic hash' AS response_sha256, '/synthetic' AS response_path
    FROM VALUES
      (DATE '2025-01-01', 100.0, TIMESTAMP '2025-02-01 00:00:00', 'a_old', 'valid'),
      (DATE '2025-01-01', 101.0, TIMESTAMP '2025-02-02 00:00:00', 'b_new', 'valid'),
      (DATE '2025-02-01', 200.0, TIMESTAMP '2025-03-01 00:00:00', 'a_old', 'valid'),
      (DATE '2025-02-01', NULL,  TIMESTAMP '2025-03-02 00:00:00', 'b_new', 'missing_value'),
      (DATE '2025-03-01', 300.0, TIMESTAMP '2025-04-01 00:00:00', 'a_tie', 'valid'),
      (DATE '2025-03-01', 303.0, TIMESTAMP '2025-04-01 00:00:00', 'z_tie', 'valid')
    AS v(observation_period, value, acquired_at, capture_id, row_status)
),
selected AS (
    {{ current_fred_rows('fixture') }}
),
actual AS (
    SELECT observation_period, value, capture_id, row_status FROM selected
),
expected AS (
    SELECT observation_period, CAST(value AS DECIMAL(18, 6)) AS value,
           capture_id, row_status
    FROM VALUES
      (DATE '2025-01-01', 101.0, 'b_new', 'valid'),
      (DATE '2025-02-01', NULL, 'b_new', 'missing_value'),
      (DATE '2025-03-01', 303.0, 'z_tie', 'valid')
    AS v(observation_period, value, capture_id, row_status)
),
missing AS (SELECT * FROM expected EXCEPT ALL SELECT * FROM actual),
extra AS (SELECT * FROM actual EXCEPT ALL SELECT * FROM expected)
SELECT 'missing_or_mismatched' AS issue, * FROM missing
UNION ALL
SELECT 'extra_or_mismatched' AS issue, * FROM extra