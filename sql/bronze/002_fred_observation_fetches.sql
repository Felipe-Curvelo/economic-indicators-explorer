CREATE TABLE IF NOT EXISTS
  workspace.economic_indicators_bronze.fred_observation_fetches (
    provider STRING,
    series_id STRING,
    capture_id STRING,
    observation_index INT,
    raw_date STRING,
    raw_value STRING,
    source_realtime_start STRING,
    source_realtime_end STRING,
    captured_at STRING,
    response_sha256 STRING,
    request_sha256 STRING,
    manifest_sha256 STRING,
    response_path STRING,
    request_path STRING,
    manifest_path STRING
  ) USING DELTA;