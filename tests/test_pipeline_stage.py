from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import ast
import hashlib
import re
import calendar
from datetime import date, datetime
import json
import pytest
from tools import run_pipeline_stage as pipeline
from tools.prepare_bronze_job import prepare


def test_whole_month_window_is_bounded():
    assert pipeline.window('2024-01-01', '2025-12-31') == 24
    assert pipeline.window('2025-01-01', '2025-03-31') == 3
    for start, end in [('2024-01-02', '2024-03-31'), ('2024-01-01', '2024-03-30'),
                       ('2024-01-01', '2026-01-31'), ('2025-03-01', '2025-01-31')]:
        with pytest.raises(ValueError):
            pipeline.window(start, end)


def test_job_notebook_contains_only_four_ingestion_cells(tmp_path):
    source = pipeline.PROJECT / 'notebooks/bronze/ingest_fred_capture.ipynb'
    original = source.read_bytes()
    output = tmp_path / 'job.ipynb'
    prepare(source, output)
    notebook = json.loads(output.read_text())
    assert len(notebook['cells']) == 4
    body = '\n'.join(''.join(cell['source']) for cell in notebook['cells'])
    assert 'task5_' not in body and 'dbutils.notebook.exit(json.dumps(load_summary))' in body
    assert 'for offset in range(count)' in body
    assert source.read_bytes() == original
    for cell in notebook['cells']:
        assert not cell['outputs'] and cell['execution_count'] is None
        compile(''.join(cell['source']), '<job-cell>', 'exec')


def test_acquire_reuse_uses_saved_captures_without_fetch(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, 'PIPELINES', tmp_path)
    settings = {'start': '2025-01-01', 'end': '2025-03-31', 'reuse_batch': 'a' * 32}
    captures = {}
    for number, series in enumerate(pipeline.SERIES):
        folder = tmp_path / f'{number:032x}'
        folder.mkdir()
        (folder / 'request.json').write_text(json.dumps({'parameters': {
            'series_id': series, 'observation_start': settings['start'], 'observation_end': settings['end']}}))
        (folder / 'manifest.json').write_text(json.dumps({'status': 'success', 'capture_id': folder.name}))
        captures[series] = str(folder)
    previous = tmp_path / settings['reuse_batch'] / 'state.json'
    pipeline.save(previous, {'settings': settings, 'captures': captures})
    command = Mock(side_effect=AssertionError('Reuse must not fetch'))
    monkeypatch.setattr(pipeline, 'command', command)
    state = {'settings': settings, 'captures': {}}
    pipeline.acquire(tmp_path, tmp_path / 'new/state.json', state)
    assert state['captures'] == captures
    command.assert_not_called()


def test_job_validator_accepts_bounded_backfill_and_rejects_missing_month(tmp_path):
    output = tmp_path / 'job.ipynb'
    prepare(pipeline.PROJECT / 'notebooks/bronze/ingest_fred_capture.ipynb', output)
    code = ''.join(json.loads(output.read_text())['cells'][1]['source'])
    function = next(node for node in ast.parse(code).body
                    if isinstance(node, ast.FunctionDef) and node.name == 'validate_capture_bundle')
    namespace = dict(Path=Path, json=json, hashlib=hashlib, re=re,
                     date=date, datetime=datetime, calendar=calendar)
    exec(compile(ast.Module(body=[function], type_ignores=[]), '<validator>', 'exec'), namespace)
    path = Path('/Volumes/workspace/economic_indicators_bronze/raw_captures/fred/' + 'a' * 32)
    request = {'provider': 'FRED', 'credential_omitted': True,
               'endpoint': 'https://api.stlouisfed.org/fred/series/observations',
               'parameters': {'series_id': 'UNRATE', 'file_type': 'json',
                              'observation_start': '2025-01-01', 'observation_end': '2025-03-31',
                              'units': 'lin', 'sort_order': 'asc', 'limit': 1000, 'offset': 0}}
    payload = {'count': 3, 'offset': 0, 'observations': [
        {'date': f'2025-{month:02d}-01', 'value': '4.00'} for month in (1, 2, 3)]}
    body = json.dumps(payload).encode()
    manifest = {'capture_id': path.name, 'status': 'success', 'http_status': 200,
                'error_code': None, 'row_count': 3, 'response_sha256': hashlib.sha256(body).hexdigest(),
                'started_at': '2026-01-01T10:00:00+00:00', 'finished_at': '2026-01-01T10:01:00+00:00'}
    result = namespace['validate_capture_bundle'](path, json.dumps(request).encode(), body, json.dumps(manifest).encode())
    assert len(result['payload']['observations']) == 3
    payload['observations'].pop()
    body = json.dumps(payload).encode()
    manifest['response_sha256'] = hashlib.sha256(body).hexdigest()
    with pytest.raises(AssertionError, match='Incomplete'):
        namespace['validate_capture_bundle'](path, json.dumps(request).encode(), body, json.dumps(manifest).encode())


def test_export_rejects_wrong_capture_before_publication(serving_export, tmp_path, monkeypatch):
    payload = json.loads(serving_export.read_text())
    payload['dbt_invocation_id'] = 'this-build'
    (tmp_path / 'gold-export.json').write_text(json.dumps(payload))
    monkeypatch.setattr(pipeline, 'command', Mock())
    state = {'settings': {'start': '2025-01-01', 'end': '2025-03-31'},
             'build_invocation_id': 'this-build',
             'captures': {series: '/capture/new-capture' for series in pipeline.SERIES}}
    with pytest.raises(ValueError, match='not current'):
        pipeline.export(tmp_path, tmp_path / 'state.json', state)
    assert 'validated_export_sha256' not in state


def test_changed_export_cannot_reach_publisher(tmp_path, monkeypatch):
    # No SDK import or cloud call: inject only the successful-build lookup.
    import sys
    fake = SimpleNamespace(successful_gold_build=lambda path: {'invocation_id': 'build-a'})
    monkeypatch.setitem(sys.modules, 'tools.export_gold_snapshot', fake)
    (tmp_path / 'gold-export.json').write_text('changed')
    command = Mock()
    monkeypatch.setattr(pipeline, 'command', command)
    state = {'build_invocation_id': 'build-a', 'validated_export_sha256': 'old-hash'}
    with pytest.raises(ValueError, match='gate changed'):
        pipeline.publish(tmp_path, tmp_path / 'state.json', state)
    command.assert_not_called()