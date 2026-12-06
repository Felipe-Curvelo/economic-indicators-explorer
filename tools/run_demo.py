"""Publish invented observations to a separate local demo database."""
from pathlib import Path
import argparse
import json
from economic_api.snapshot import DEFAULT_DB, publish_snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    destination = args.output.expanduser().resolve()
    if destination == DEFAULT_DB.resolve() or destination.name != 'demo.sqlite3':
        parser.error('Use a separate file named demo.sqlite3; never the live current.sqlite3.')
    fixture = Path(__file__).resolve().parents[1] / 'fixtures/serving/synthetic-gold-export.json'
    result = publish_snapshot(fixture, destination)
    print('SYNTHETIC DEMO ONLY: all observations are invented, not official FRED data.')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()