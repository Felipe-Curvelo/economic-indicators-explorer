"""One local Airflow stage. Run with the existing dbt environment's Python."""
from datetime import date
from pathlib import Path
import argparse
import calendar
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time

PROJECT = Path(__file__).resolve().parents[1]
HOME = Path.home()
APP_PYTHON = HOME / '.venvs/economic-indicators-explorer/bin/python'
DBT_PYTHON = HOME / '.venvs/economic-indicators-dbt/bin/python'
CLI = HOME / '.local/share/economic-indicators/databricks-cli/1.26.0/databricks'
PIPELINES = PROJECT / 'data/generated/pipeline'
REMOTE = '/Volumes/workspace/economic_indicators_bronze/raw_captures/fred'
SERIES = ('CPIAUCSL', 'UNRATE', 'FEDFUNDS')


def window(start_text, end_text):
    start, end = date.fromisoformat(start_text), date.fromisoformat(end_text)
    count = (end.year - start.year) * 12 + end.month - start.month + 1
    if (start.isoformat() != start_text or end.isoformat() != end_text or
            start.day != 1 or end.day != calendar.monthrange(end.year, end.month)[1]
            or start > end or not 1 <= count <= 24):
        raise ValueError('Use a complete calendar-month window, 1-24 months.')
    return count


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    os.replace(temporary, path)


def command(args, **kwargs):
    subprocess.run([str(arg) for arg in args], cwd=PROJECT, check=True, **kwargs)


def load_state():
    run = os.environ['STUDY_PIPELINE_RUN']
    key = hashlib.sha256(run.encode()).hexdigest()[:32]
    folder = PIPELINES / key
    path = folder / 'state.json'
    settings = {
        'start': os.environ['STUDY_START'], 'end': os.environ['STUDY_END'],
        'reuse_batch': os.environ.get('STUDY_REUSE_BATCH', ''),
        'force_quality_failure': os.environ.get('STUDY_FORCE_QUALITY_FAILURE', 'false'),
    }
    window(settings['start'], settings['end'])
    if settings['force_quality_failure'] not in ('true', 'false'):
        raise ValueError('Failure parameter must be true or false.')
    if not re.fullmatch(r'([a-f0-9]{32})?', settings['reuse_batch']):
        raise ValueError('Invalid reuse batch identifier.')
    if path.exists():
        state = json.loads(path.read_text())
        if state['settings'] != settings:
            raise ValueError('Existing run settings changed; trigger a new DAG run.')
    else:
        state = {'batch_id': key, 'settings': settings, 'captures': {}, 'remote_runs': {}}
        save(path, state)
    print(f'Batch ID: {key}', flush=True)
    return folder, path, state


def capture_identity(path, series, settings):
    request = json.loads((path / 'request.json').read_text())
    manifest = json.loads((path / 'manifest.json').read_text())
    params = request['parameters']
    if (manifest['status'] != 'success' or manifest['capture_id'] != path.name
            or params['series_id'] != series or params['observation_start'] != settings['start']
            or params['observation_end'] != settings['end']):
        raise ValueError('Capture does not match this batch.')
    # Full source/hash/date validation remains in the accepted Bronze validator.
    return str(path)


def acquire(folder, state_path, state):
    settings = state['settings']
    previous = None
    if settings['reuse_batch']:
        previous = json.loads((PIPELINES / settings['reuse_batch'] / 'state.json').read_text())
        if any(previous['settings'][key] != settings[key] for key in ('start', 'end')):
            raise ValueError('Reuse requires the same requested window.')
    for series in SERIES:
        if series in state['captures']:
            capture_identity(Path(state['captures'][series]), series, settings)
            continue
        if previous is not None:
            path = Path(previous['captures'][series])
        else:
            output = PROJECT / 'data/raw/pipeline' / state['batch_id'] / series
            # Recover a completed local fetch if the worker stopped before saving state.
            candidates = []
            for manifest_file in output.glob('*/manifest.json'):
                if json.loads(manifest_file.read_text()).get('status') == 'success':
                    candidates.append(manifest_file.parent)
            if len(candidates) > 1:
                raise ValueError('Ambiguous successful fetches; review this batch.')
            if not candidates:
                command([APP_PYTHON, '-m', 'tools.fetch_fred', '--series-id', series,
                         '--start-date', settings['start'], '--end-date', settings['end'],
                         '--output-dir', output])
                candidates = [p.parent for p in output.glob('*/manifest.json')
                              if json.loads(p.read_text()).get('status') == 'success']
            if len(candidates) != 1:
                raise ValueError('Expected one successful capture for this series.')
            path = candidates[0]
        state['captures'][series] = capture_identity(path, series, settings)
        save(state_path, state)
    print('Acquisition ready: three capture references; failed attempts remain preserved.')


def upload(client, state):
    from databricks.sdk.errors import NotFound
    for series in SERIES:
        path = Path(state['captures'][series])
        client.files.create_directory(f'{REMOTE}/{path.name}')
        for name in ('request.json', 'response.json', 'manifest.json'):
            remote_path = f'{REMOTE}/{path.name}/{name}'
            body = (path / name).read_bytes()
            try:
                response = client.files.download(remote_path)
            except NotFound:
                with (path / name).open('rb') as stream:
                    client.files.upload(remote_path, stream, overwrite=False)
            else:
                try:
                    existing = response.contents.read()
                finally:
                    response.contents.close()
                if existing != body:
                    raise ValueError('Remote capture differs; immutable files must not be overwritten.')
    print('Upload ready: nine immutable files; existing identical files reused.')


def wait_run(client, run_id, *, timeout=900, sleep=time.sleep, clock=time.monotonic):
    from databricks.sdk.service.jobs import RunLifeCycleState, RunResultState
    deadline = clock() + timeout
    while True:
        run = client.jobs.get_run(run_id)
        state = run.state
        if state and state.life_cycle_state in (
                RunLifeCycleState.TERMINATED, RunLifeCycleState.SKIPPED,
                RunLifeCycleState.INTERNAL_ERROR):
            if state.result_state != RunResultState.SUCCESS:
                raise RuntimeError(f'Databricks run {run_id} failed; inspect its task in the workspace.')
            return run
        if clock() >= deadline:
            client.jobs.cancel_run(run_id)
            raise TimeoutError(f'Cancellation requested for run {run_id}; verify termination before recovery.')
        sleep(15)


def ingest(client, state_path, state):
    job_id = int(os.environ['ECONOMIC_INGEST_JOB_ID'])
    count = window(state['settings']['start'], state['settings']['end'])
    for series in SERIES:
        capture_id = Path(state['captures'][series]).name
        if series not in state['remote_runs']:
            token = hashlib.sha256(f"{state['batch_id']}:{series}".encode()).hexdigest()
            run_id = client.jobs.run_now(
                job_id=job_id, idempotency_token=token,
                notebook_params={'capture_dir': f'{REMOTE}/{capture_id}'},
            ).response.run_id
            state['remote_runs'][series] = run_id
            save(state_path, state)
        run_id = state['remote_runs'][series]
        print(f'Ingest {series}: Databricks run {run_id}', flush=True)
        run = wait_run(client, run_id)
        tasks = [task for task in (run.tasks or []) if task.task_key == 'ingest_capture']
        if len(tasks) != 1:
            raise ValueError('Expected the single ingest_capture notebook task.')
        output = client.jobs.get_run_output(tasks[0].run_id)
        if output.notebook_output is None or output.notebook_output.truncated:
            raise ValueError('Missing/truncated notebook result.')
        result = json.loads(output.notebook_output.result)
        if (result['capture_id'] != capture_id or result['series_id'] != series
                or result['after_count'] != count
                or result['rows_added'] not in (0, count)):
            raise ValueError('Notebook ingestion summary differs from the batch.')
    print('Bronze ready: all three notebook runs succeeded sequentially.')


def build(folder, state_path, state):
    import yaml
    profiles_dir = HOME / '.config/economic-indicators/dbt'
    profiles = yaml.safe_load((profiles_dir / 'profiles.yml').read_text())
    credentials = dict(profiles['economic_indicators']['outputs']['analytics'])
    credentials.pop('auth_type', None)
    credentials['token'] = "{{ env_var('ECONOMIC_PIPELINE_TOKEN') }}"
    # Exchange existing CLI OAuth state for an ephemeral worker credential.
    response = subprocess.run([str(CLI), 'auth', 'token', '--profile', 'ECONOMIC_INDICATORS'],
                              capture_output=True, text=True)
    if response.returncode:
        raise RuntimeError('Renew the existing CLI OAuth login, then trigger a recovery run.')
    environment = os.environ.copy()
    environment['ECONOMIC_PIPELINE_TOKEN'] = json.loads(response.stdout)['access_token']
    environment['DBT_SEND_ANONYMOUS_USAGE_STATS'] = 'false'
    environment.pop('DATABRICKS_CONFIG_PROFILE', None)
    # Only an env_var reference reaches disk; no token is written into YAML.
    with tempfile.TemporaryDirectory(prefix='pipeline-', dir=profiles_dir) as private:
        os.chmod(private, 0o700)
        profile = Path(private) / 'profiles.yml'
        profile.write_text(yaml.safe_dump({'economic_indicators': {
            'target': 'analytics', 'outputs': {'analytics': credentials}}}))
        os.chmod(profile, 0o600)
        command([DBT_PYTHON.with_name('dbt'), 'build',
                 '--project-dir', PROJECT / 'dbt/economic_indicators',
                 '--profiles-dir', private, '--target', 'analytics',
                 '--select', 'tag:silver', 'tag:gold', 'tag:pipeline_gate',
                 '--vars', json.dumps({'force_quality_failure': state['settings']['force_quality_failure'] == 'true'}),
                 '--target-path', folder / 'dbt-target',
                 '--log-path', profiles_dir / 'logs' / state['batch_id']], env=environment)
    from tools.export_gold_snapshot import successful_gold_build
    metadata = successful_gold_build(folder / 'dbt-target')
    state['build_invocation_id'] = metadata['invocation_id']
    save(state_path, state)


def export(folder, state_path, state):
    command([DBT_PYTHON, '-m', 'tools.export_gold_snapshot',
             '--dbt-target-dir', folder / 'dbt-target', '--output', folder / 'gold-export.json'])
    payload = json.loads((folder / 'gold-export.json').read_text())
    if payload['dbt_invocation_id'] != state['build_invocation_id']:
        raise ValueError('Export does not reference this run build.')
    from economic_api.snapshot import validate_export
    rows = validate_export(payload)
    selected = [row for row in rows if state['settings']['start'] <= row['observation_period'] <= state['settings']['end']]
    if len(selected) != 3 * window(state['settings']['start'], state['settings']['end']):
        raise ValueError('Export does not contain the requested window.')
    if any(row['capture_id'] != Path(state['captures'][row['series_id']]).name for row in selected):
        raise ValueError('Gold is not current for this batch; do not publish.')
    state['validated_export_sha256'] = hashlib.sha256((folder / 'gold-export.json').read_bytes()).hexdigest()
    save(state_path, state)


def publish(folder, state_path, state):
    from tools.export_gold_snapshot import successful_gold_build
    build = successful_gold_build(folder / 'dbt-target')
    source = folder / 'gold-export.json'
    if (build['invocation_id'] != state['build_invocation_id']
            or hashlib.sha256(source.read_bytes()).hexdigest() != state['validated_export_sha256']):
        raise ValueError('Publication gate changed; rerun the affected stage.')
    # Run the publisher in application Python, keeping environment roles separate.
    command([APP_PYTHON, '-m', 'tools.publish_serving_snapshot', '--input', source])
    print('Published this batch. API readers see the new snapshot on their next request.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('acquire', 'upload', 'ingest', 'build', 'export', 'publish'))
    stage = parser.parse_args().stage
    folder, path, state = load_state()
    if stage == 'acquire':
        acquire(folder, path, state)
    elif stage in ('upload', 'ingest'):
        from databricks.sdk import WorkspaceClient
        client = WorkspaceClient(profile='ECONOMIC_INDICATORS')
        if stage == 'upload':
            upload(client, state)
        else:
            ingest(client, path, state)
    elif stage == 'build':
        build(folder, path, state)
    elif stage == 'export':
        export(folder, path, state)
    else:
        publish(folder, path, state)


if __name__ == '__main__':
    main()