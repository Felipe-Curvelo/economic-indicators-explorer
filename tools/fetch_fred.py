import argparse
from pathlib import Path
import hashlib
import json
import uuid
import os
import sys
from datetime import date, datetime, timezone
import time


import httpx


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Capture a bounded FRED observation window."
    )
    parser.add_argument(
        "--series-id", required=True,
        choices=["CPIAUCSL", "UNRATE", "FEDFUNDS"],
    )
    parser.add_argument("--start-date", required=True)
    parser.add_argument("--end-date", required=True)
    parser.add_argument("--output-dir", required=True, type=Path)
    return parser

def request_observations(
        client: httpx.Client,
        public_params:dict,
        api_key: str,
) -> httpx.Response:
    request_params = {**public_params, "api_key": api_key}
    return client.get(
        "https://api.stlouisfed.org/fred/series/observations",
        params=request_params,
    )

def finish_capture(
    capture_dir: Path,
    started_at: str,
    *,
    status: str,
    attempts: int,
    response: httpx.Response | None = None,
    row_count: int | None = None,
    error_code: str | None = None,
) -> int:
    response_hash = None
    if response is not None:
        raw_body = response.content
        (capture_dir / "response.json").write_bytes(raw_body)
        response_hash = hashlib.sha256(raw_body).hexdigest()

    manifest = {
        "capture_id": capture_dir.name,
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "attempts": attempts,
        "http_status": response.status_code if response is not None else None,
        "row_count": row_count,
        "response_sha256": response_hash,
        "error_code": error_code,
    }
    (capture_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"Capture folder: {capture_dir}")
    print(f"Status: {status}")
    print(f"Rows: {row_count}")
    print(f"Attempts: {attempts}")
    return 1 if status == "failed" else 0

def validate_payload(payload: object, start: date, end: date) -> str | None:
    if not isinstance(payload, dict):
        return "invalid_payload"
    if "error_code" in payload or "error_message" in payload:
        return "fred_error_payload"

    observations = payload.get("observations")
    count = payload.get("count")
    offset = payload.get("offset")

    if not isinstance(observations, list):
        return "invalid_observations"
    if type(count) is not int or count < 0:
        return "invalid_count"
    if type(offset) is not int or offset != 0:
        return "invalid_offset"
    if count != len(observations):
        return "incomplete_response"

    seen = set()
    previous_period = None
    for observation in observations:
        if not isinstance(observation, dict):
            return "invalid_observation"

        raw_date = observation.get("date")
        if not isinstance(raw_date, str):
            return "invalid_observation_date"
        try:
            period = date.fromisoformat(raw_date)
        except ValueError:
            return "invalid_observation_date"
        if period.isoformat() != raw_date:
            return "invalid_observation_date"
        if not start <= period <= end:
            return "observation_outside_range"
        if not isinstance(observation.get("value"), str):
            return "invalid_observation_value"
        if period in seen:
            return "duplicate_period"
        if previous_period is not None and period < previous_period:
            return "unordered_periods"

        seen.add(period)
        previous_period = period


def request_with_retries(
    client: httpx.Client,
    public_params: dict,
    api_key: str,
    *,
    sleep_fn=time.sleep,
) -> tuple[httpx.Response | None, int, str | None]:
    retryable_statuses = {500, 502, 503, 504}

    for attempt in range(1, 4):
        response = None
        error_code = None
        try:
            response = request_observations(client, public_params, api_key)
        except httpx.TimeoutException:
            error_code = "timeout"
        except httpx.NetworkError:
            error_code = "network_error"
        except httpx.RequestError:
            return None, attempt, "request_error"
        else:
            if response.status_code not in retryable_statuses:
                return response, attempt, None

        if attempt == 3:
            return response, attempt, error_code

        sleep_fn(attempt)

    raise RuntimeError("Retry loop exited unexpectedly")

def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        start = date.fromisoformat(args.start_date)
        end = date.fromisoformat(args.end_date)
    except ValueError:
        parser.error("Dates must be valid and use YYYY-MM-DD format.")

    if start > end:
        parser.error("Start date must not be after end date.")

    month_count = (end.year - start.year) * 12 + end.month - start.month + 1

    if month_count > 24:
        parser.error("The requested window must not exceed 24 calendar months.")

    api_key = os.environ.get("FRED_API_KEY")
    if not api_key:
        print("FRED_API_KEY is not set", file=sys.stderr)
        return 1

    public_params = {
        "series_id": args.series_id,
        "file_type": "json",
        "observation_start": start.isoformat(),
        "observation_end": end.isoformat(),
        "units": "lin",
        "sort_order": "asc",
        "limit": 1000,
        "offset": 0,
    }

    started_at = datetime.now(timezone.utc).isoformat()
    capture_dir = args.output_dir / uuid.uuid4().hex
    capture_dir.mkdir(parents=True, exist_ok=False)

    request_metadata = {
        "provider": "FRED",
        "endpoint": "https://api.stlouisfed.org/fred/series/observations",
        "credential_omitted": True,
        "parameters": public_params,
    }
    (capture_dir / "request.json").write_text(
        json.dumps(request_metadata, indent=2) + "\n",
        encoding="utf-8",
    )

    with httpx.Client(
        timeout=httpx.Timeout(30.0, connect=10.0),
        follow_redirects=False,
    ) as client:
        response, attempts, request_error = request_with_retries(
            client, public_params, api_key,
        )

    if response is None:
        return finish_capture(
            capture_dir, started_at,
            status="failed", attempts=attempts, error_code=request_error,
        )

    if response.status_code != 200:
        return finish_capture(
            capture_dir, started_at,
            status="failed", response=response, attempts=attempts,
            error_code=f"http_{response.status_code}",
        )

    try:
        payload = response.json()
    except ValueError:
        return finish_capture(
            capture_dir, started_at,
            status="failed", response=response, error_code="invalid_json", attempts=attempts,
        )

    validation_error = validate_payload(payload, start, end)
    if validation_error is not None:
        return finish_capture(
            capture_dir, started_at,
            status="failed", response=response, error_code=validation_error, attempts=attempts,
        )

    observations = payload["observations"]

    return finish_capture(
        capture_dir, started_at,
        status="success" if observations else "empty", attempts=attempts,
        response=response, row_count=len(observations),
    )
 
if __name__ == "__main__":
    raise SystemExit(main())