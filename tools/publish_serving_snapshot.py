import argparse
import json
from pathlib import Path
from economic_api.snapshot import DEFAULT_DB, publish_snapshot


def main():
    parser = argparse.ArgumentParser(description="Publish a validated local SQLite snapshot.")
    parser.add_argument("--input", type=Path, default=Path("data/generated/serving/gold-export.json"))
    parser.add_argument("--output", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    metadata = publish_snapshot(args.input, args.output)
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()