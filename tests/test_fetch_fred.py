from datetime import date

import httpx
import pytest

from tools.fetch_fred import request_with_retries, validate_payload
import hashlib
import json
import sys
from tools import fetch_fred

# Invented data, with deliberate spaces/newline for preservation checks.
SYNTHETIC_BODY = (
    b'{ "count":1, "offset":0, "observations":['
    b'{"date":"2025-01-01", "value":"123.45"}] }\n'
)

@pytest.mark.parametrize(
    "events, expected_waits, expected_status, expected_error",
    [
        ([200], [], 200, None),
        ([503, 200], [1], 200, None),
        (["timeout", "timeout", "timeout"], [1, 2], None, "timeout"),
        ([503, 503, 503], [1, 2], 503, None),
        ([503, "network", 200], [1, 2], 200, None),
        ([400], [], 400, None),
        ([429], [], 429, None),
        (["invalid_payload"], [], 200, None),
    ],
)
def test_retry_scenarios(
    events,
    expected_waits,
    expected_status,
    expected_error,
):
    calls = []
    delays = []

    def handler(request):
        calls.append(request)
        event = events[len(calls) - 1]

        if event == "timeout":
            raise httpx.ReadTimeout(
                "Simulated timeout",
                request=request,
            )

        if event == "network":
            raise httpx.ConnectError(
                "Simulated connection failure",
                request=request,
            )

        if event == "invalid_payload":
            return httpx.Response(
                200,
                json={"unexpected": "structure"},
            )

        # Invented observation used only for this test.
        return httpx.Response(
            event,
            json={
                "count": 1,
                "offset": 0,
                "observations": [
                    {"date": "2025-01-01", "value": "123.45"}
                ],
            },
        )

    with httpx.Client(
        transport=httpx.MockTransport(handler)
    ) as client:
        response, attempts, error = request_with_retries(
            client,
            public_params={"series_id": "CPIAUCSL"},
            api_key="a" * 32,
            sleep_fn=delays.append,
        )

    assert attempts == len(events)
    assert len(calls) == len(events)
    assert delays == expected_waits
    assert error == expected_error

    actual_status = (
        response.status_code if response is not None else None
    )
    assert actual_status == expected_status

    if events[-1] == "invalid_payload":
        # Validate content separately after the HTTP request stops.
        assert validate_payload(
            response.json(),
            date(2025, 1, 1),
            date(2025, 3, 31),
        ) is not None


@pytest.fixture
def run_capture(tmp_path, monkeypatch, capsys):
    real_client = httpx.Client
    real_retry = fetch_fred.request_with_retries
    output_root = tmp_path / "captures"

    def run(body, *, status_code=200, api_key="a" * 32, transport_error=None):
        requests = []
        delays = []

        def handler(request):
            requests.append(request)
            if transport_error == "timeout":
                raise httpx.ReadTimeout("Simulated timeout", request=request)
            return httpx.Response(status_code, content=body)

        def make_client(**kwargs):
            return real_client(transport=httpx.MockTransport(handler), **kwargs)

        def retry_without_waiting(client, params, key):
            return real_retry(client, params, key, sleep_fn=delays.append)

        monkeypatch.setattr(fetch_fred.httpx, "Client", make_client)
        monkeypatch.setattr(fetch_fred, "request_with_retries", retry_without_waiting)
        if api_key is None:
            monkeypatch.delenv("FRED_API_KEY", raising=False)
        else:
            monkeypatch.setenv("FRED_API_KEY", api_key)
        monkeypatch.setattr(sys, "argv", [
            "fetch_fred.py",
            "--series-id", "CPIAUCSL",
            "--start-date", "2025-01-01",
            "--end-date", "2025-03-31",
            "--output-dir", str(output_root),
        ])
        before = set(output_root.glob("*"))
        exit_code = fetch_fred.main()
        console = capsys.readouterr()
        return {
            "exit_code": exit_code,
            "new_folders": set(output_root.glob("*")) - before,
            "requests": requests,
            "delays": delays,
            "stdout": console.out,
            "stderr": console.err,
        }

    return run







def test_capture_preserves_body_and_hash(run_capture):
    result = run_capture(SYNTHETIC_BODY)
    assert result["exit_code"] == 0
    assert len(result["new_folders"]) == 1
    folder = next(iter(result["new_folders"]))
    assert (folder / "response.json").read_bytes() == SYNTHETIC_BODY
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["status"] == "success"
    assert manifest["row_count"] == 1
    assert manifest["http_status"] == 200
    assert manifest["attempts"] == 1
    assert manifest["response_sha256"] == hashlib.sha256(SYNTHETIC_BODY).hexdigest()


def test_missing_key_stops_before_request(run_capture):
    result = run_capture(SYNTHETIC_BODY, api_key=None)
    assert result["exit_code"] == 1
    assert result["requests"] == []
    assert result["new_folders"] == set()
    assert "FRED_API_KEY is not set" in result["stderr"]


def test_partial_response_is_failed_and_preserved(run_capture):
    body = b'{"count":2,"offset":0,"observations":[]}'
    result = run_capture(body)
    assert result["exit_code"] == 1
    folder = next(iter(result["new_folders"]))
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["status"] == "failed"
    assert manifest["error_code"] == "incomplete_response"
    assert (folder / "response.json").read_bytes() == body


def test_rerun_preserves_first_capture(run_capture):
    first = run_capture(SYNTHETIC_BODY)
    assert first["exit_code"] == 0
    first_folder = next(iter(first["new_folders"]))
    original_response = (first_folder / "response.json").read_bytes()
    original_manifest = (first_folder / "manifest.json").read_bytes()

    second = run_capture(SYNTHETIC_BODY)
    assert second["exit_code"] == 0
    second_folder = next(iter(second["new_folders"]))

    assert first_folder != second_folder
    assert first_folder.exists() and second_folder.exists()
    assert (first_folder / "response.json").read_bytes() == original_response
    assert (first_folder / "manifest.json").read_bytes() == original_manifest


def test_empty_response_is_recorded_as_empty(run_capture):
    body = b'{"count":0,"offset":0,"observations":[]}'
    result = run_capture(body)
    folder = next(iter(result["new_folders"]))
    manifest = json.loads((folder / "manifest.json").read_text())

    assert result["exit_code"] == 0
    assert manifest["status"] == "empty"
    assert manifest["row_count"] == 0
    assert manifest["error_code"] is None
    assert (folder / "response.json").read_bytes() == body


def test_malformed_json_is_failed_and_preserved(run_capture):
    body = b'not valid json'
    result = run_capture(body)
    folder = next(iter(result["new_folders"]))
    manifest = json.loads((folder / "manifest.json").read_text())

    assert result["exit_code"] == 1
    assert manifest["status"] == "failed"
    assert manifest["error_code"] == "invalid_json"
    assert manifest["attempts"] == 1
    assert len(result["requests"]) == 1
    assert (folder / "response.json").read_bytes() == body


def test_http_error_does_not_leak_key(run_capture):
    fake_key = "a" * 32
    result = run_capture(
        b'{"error_code":400}', status_code=400, api_key=fake_key
    )
    folder = next(iter(result["new_folders"]))
    manifest = json.loads((folder / "manifest.json").read_text())
    request = json.loads((folder / "request.json").read_text())

    assert result["exit_code"] == 1
    assert manifest["status"] == "failed"
    assert manifest["http_status"] == 400
    assert manifest["error_code"] == "http_400"
    assert manifest["attempts"] == 1
    assert request["credential_omitted"] is True
    assert "api_key" not in request["parameters"]
    assert fake_key not in result["stdout"]
    assert fake_key not in result["stderr"]
    for path in folder.iterdir():
        assert fake_key not in path.read_text()


def test_final_timeout_has_no_response_file(run_capture):
    result = run_capture(b"", transport_error="timeout")
    folder = next(iter(result["new_folders"]))
    manifest = json.loads((folder / "manifest.json").read_text())

    assert result["exit_code"] == 1
    assert len(result["requests"]) == 3
    assert result["delays"] == [1, 2]
    assert manifest["status"] == "failed"
    assert manifest["attempts"] == 3
    assert manifest["error_code"] == "timeout"
    assert manifest["http_status"] is None
    assert manifest["response_sha256"] is None
    assert not (folder / "response.json").exists()


@pytest.mark.parametrize(
    "case, expected_error",
    [
        ("invalid_date", "invalid_observation_date"),
        ("outside_range", "observation_outside_range"),
        ("duplicate", "duplicate_period"),
        ("descending", "unordered_periods"),
        ("numeric_value", "invalid_observation_value"),
        ("string_count", "invalid_count"),
        ("nonzero_offset", "invalid_offset"),
    ],
)
def test_row_contract_rejects_invalid_input(case, expected_error):
    payload = json.loads(SYNTHETIC_BODY)

    if case == "invalid_date":
        payload["observations"][0]["date"] = "2025-02-30"
    elif case == "outside_range":
        payload["observations"][0]["date"] = "2025-04-01"
    elif case == "duplicate":
        row = payload["observations"][0]
        payload["observations"] = [row.copy(), row.copy()]
        payload["count"] = 2
    elif case == "descending":
        payload["observations"] = [
            {"date": "2025-03-01", "value": "123.45"},
            {"date": "2025-01-01", "value": "123.45"},
        ]
        payload["count"] = 2
    elif case == "numeric_value":
        payload["observations"][0]["value"] = 123.45
    elif case == "string_count":
        payload["count"] = "1"
    elif case == "nonzero_offset":
        payload["offset"] = 1

    before = json.dumps(payload, sort_keys=True)
    error = validate_payload(
        payload, date(2025, 1, 1), date(2025, 3, 31)
    )
    assert error == expected_error
    assert json.dumps(payload, sort_keys=True) == before