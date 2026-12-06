from datetime import datetime, timedelta, timezone
from pathlib import Path
import argparse
import json
import os
import re
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import (
    Disposition, ExecuteStatementRequestOnWaitTimeout, Format, StatementState,
)
from economic_api.snapshot import COLUMNS, GOLD_TABLE


def successful_gold_build(target_dir):
    results = json.loads((target_dir / "run_results.json").read_text())
    if results.get("args", {}).get("target") != "analytics":
        raise ValueError("Use the accepted analytics-target Gold build.")
    required = {
        "model.economic_indicators.gold_fred_monthly_changes",
        "model.economic_indicators.gold_fred_latest",
        "test.economic_indicators.assert_gold_contract",
    }
    items = results["results"]
    if not required.issubset({item["unique_id"] for item in items}):
        raise ValueError("Latest result file does not contain the completed Gold build.")
    if any(item["status"] not in ("success", "pass") for item in items):
        raise ValueError("Latest dbt result has a failed or skipped resource; do not publish.")
    return results["metadata"]


def main():
    parser = argparse.ArgumentParser(description="Export the already-validated Gold table.")
    parser.add_argument("--output", type=Path, default=Path("data/generated/serving/gold-export.json"))
    parser.add_argument("--dbt-target-dir", type=Path, default=Path("dbt/economic_indicators/target/phase04"))
    args = parser.parse_args()
    build = successful_gold_build(args.dbt_target_dir)
    http_path = os.environ.get("ECONOMIC_DBT_HTTP_PATH", "")
    match = re.fullmatch(r"/sql/1\.0/warehouses/([a-fA-F0-9]+)", http_path)
    if not match:
        raise ValueError("Set ECONOMIC_DBT_HTTP_PATH to the existing warehouse HTTP path.")
    client = WorkspaceClient(profile="ECONOMIC_INDICATORS")
    # Epoch microseconds avoid depending on the SQL session's display timezone.
    selections = [
        "unix_micros(acquired_at) AS acquired_at" if name == "acquired_at" else name
        for name in COLUMNS
    ]
    result = client.statement_execution.execute_statement(
        statement=f"SELECT {', '.join(selections)} FROM {GOLD_TABLE} ORDER BY series_id, observation_period",
        warehouse_id=match.group(1), format=Format.JSON_ARRAY,
        disposition=Disposition.INLINE, wait_timeout="50s",
        on_wait_timeout=ExecuteStatementRequestOnWaitTimeout.CANCEL,
    )
    if result.status is None or result.status.state != StatementState.SUCCEEDED:
        raise RuntimeError("Gold export did not succeed within the bounded wait; inspect the existing warehouse before retrying.")
    manifest = result.manifest
    if manifest is None or manifest.truncated or manifest.total_chunk_count != 1:
        raise ValueError("Export is truncated or not a single small result; do not publish it.")
    names = [column.name for column in manifest.schema.columns]
    if names != list(COLUMNS) or result.result is None:
        raise ValueError("Unexpected Gold result schema.")
    data = result.result.data_array or []
    if len(data) != manifest.total_row_count or any(len(row) != len(COLUMNS) for row in data):
        raise ValueError("Incomplete Gold result.")
    rows = [dict(zip(COLUMNS, row)) for row in data]
    epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
    for row in rows:
        row["acquired_at"] = (epoch + timedelta(microseconds=int(row["acquired_at"]))).isoformat()
    payload = {
        "format_version": 1, "source_table": GOLD_TABLE,
        "dbt_invocation_id": build["invocation_id"], "dbt_built_at": build["generated_at"],
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "row_count": len(rows), "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"Exported {len(rows)} Gold observations to {args.output}")


if __name__ == "__main__":
    main()