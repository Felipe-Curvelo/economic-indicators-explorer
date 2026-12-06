"""Create a bounded job notebook from the accepted ingestion cells."""
from pathlib import Path
import json


def prepare(source, destination):
    notebook = json.loads(Path(source).read_text())
    cells = notebook['cells'][:4]
    assert len(cells) == 4 and all(c['cell_type'] == 'code' for c in cells)

    def replace(index, old, new):
        body = ''.join(cells[index]['source'])
        assert body.count(old) == 1, f'Notebook changed: review replacement in cell {index + 1}.'
        cells[index]['source'] = body.replace(old, new).splitlines(keepends=True)

    replace(1, 'from datetime import datetime', 'from datetime import date, datetime\nimport calendar')
    replace(1, '    assert type(manifest["row_count"]) is int and manifest["row_count"] == 24, "Expected 24 rows"', '')
    replace(1, '    expected_params = {', '''    start = date.fromisoformat(params["observation_start"])
    end = date.fromisoformat(params["observation_end"])
    assert start.day == 1 and end.day == calendar.monthrange(end.year, end.month)[1], "Use whole months"
    count = (end.year - start.year) * 12 + end.month - start.month + 1
    assert start <= end and 1 <= count <= 24, "Window must contain 1-24 months"
    assert type(manifest["row_count"]) is int and manifest["row_count"] == count, "Unexpected manifest count"
    expected_params = {''')
    replace(1, '"observation_start": "2024-01-01", "observation_end": "2025-12-31",', '"observation_start": start.isoformat(), "observation_end": end.isoformat(),')
    replace(1, 'payload["count"] == 24', 'payload["count"] == count')
    replace(1, 'len(observations) == 24', 'len(observations) == count')
    replace(1, '''    expected_dates = [
        f"{year}-{month:02d}-01"
        for year in (2024, 2025)
        for month in range(1, 13)
    ]''', '''    expected_dates = [
        date((start.year * 12 + start.month - 1 + offset) // 12,
             (start.year * 12 + start.month - 1 + offset) % 12 + 1, 1).isoformat()
        for offset in range(count)
    ]''')
    replace(2, 'assert incoming_df.count() == 24, "Expected 24 source rows."', 'expected_count = len(checked["payload"]["observations"])\nassert len(source_records) == expected_count, "Unexpected source count."')
    replace(3, 'assert len(after_records) == 24, "Post-MERGE capture row count is not 24."', 'assert len(after_records) == expected_count, "Unexpected post-MERGE capture row count."')
    cells[-1]['source'] += ['\n', 'dbutils.notebook.exit(json.dumps(load_summary))\n']
    for cell in cells:
        cell['metadata'] = {}
        cell['outputs'] = []
        cell['execution_count'] = None
    notebook['cells'] = cells
    # Remove copied workspace/user metadata; only the notebook format is needed.
    notebook['metadata'] = {'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'}}
    output = Path(destination)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(notebook, indent=2) + '\n')
    print(f'Prepared four ingestion cells at {output}; original notebook unchanged.')


if __name__ == '__main__':
    prepare('notebooks/bronze/ingest_fred_capture.ipynb', 'notebooks/bronze/ingest_fred_job.ipynb')