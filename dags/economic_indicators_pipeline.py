from datetime import datetime, timedelta, timezone
from pathlib import Path
from airflow.sdk import DAG, Param
from airflow.providers.standard.operators.bash import BashOperator

PROJECT = Path(__file__).resolve().parents[1]
PYTHON = Path.home() / '.venvs/economic-indicators-dbt/bin/python'

with DAG(
    dag_id='economic_indicators_pipeline',
    start_date=datetime(2026, 12, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    dagrun_timeout=timedelta(minutes=90),
    params={
        'start_date': Param('2024-01-01', type='string', format='date'),
        'end_date': Param('2025-12-31', type='string', format='date'),
        'reuse_batch': Param(None, type=['null', 'string'], pattern='^[a-f0-9]{32}$'),
        'force_quality_failure': Param(False, type='boolean'),
    },
    tags=['economic-indicators', 'manual'],
) as dag:
    tasks = []
    for stage in ('acquire', 'upload', 'ingest', 'build', 'export', 'publish'):
        tasks.append(BashOperator(
            task_id=stage,
            # User parameters go through env, never interpolated into shell code.
            bash_command=f'exec "{PYTHON}" -m tools.run_pipeline_stage {stage}',
            cwd=str(PROJECT),
            env={
                'STUDY_PIPELINE_RUN': '{{ run_id }}',
                'STUDY_START': '{{ params.start_date }}',
                'STUDY_END': '{{ params.end_date }}',
                'STUDY_REUSE_BATCH': "{{ params.reuse_batch or '' }}",
                'STUDY_FORCE_QUALITY_FAILURE': '{{ params.force_quality_failure | lower }}',
            },
            append_env=True,
            # No stdout/XCom copies of capture manifests or credentials.
            do_xcom_push=False,
            retries=1 if stage in ('upload', 'ingest', 'export') else 0,
            retry_delay=timedelta(seconds=30),
            execution_timeout=timedelta(minutes=50 if stage == 'ingest' else 20),
        ))
    for before, after in zip(tasks, tasks[1:]):
        before >> after