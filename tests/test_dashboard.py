from copy import deepcopy
from pathlib import Path
import json
import httpx
import pytest
pytest.importorskip('streamlit',reason='Run dashboard tests in the separate dashboard environment.')
from streamlit.testing.v1 import AppTest
from dashboard.data_access import DashboardDataError,validate_bundle,read_api,presentation_export
from dashboard.presentation import select_rows,latest

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def bundle():
    return json.loads((ROOT/'dashboard/data/demo.json').read_text(encoding='utf-8'))


def test_demo_is_labelled_and_first_change_stays_missing(bundle):
    validate_bundle(bundle)
    assert bundle['metadata']['data_kind']=='synthetic_demo' and len(bundle['observations'])==72
    first=next(row for row in bundle['observations'] if row['series_id']=='CPIAUCSL')
    assert first['change_percent'] is None


@pytest.mark.parametrize('defect',['duplicate','numeric','unit'])
def test_bad_consumer_data_is_reported(bundle,defect):
    if defect=='duplicate':bundle['observations'][1]=deepcopy(bundle['observations'][0])
    elif defect=='numeric':bundle['observations'][0]['value']='not-a-decimal'
    else:bundle['observations'][0]['unit']='dollars'
    with pytest.raises(DashboardDataError):validate_bundle(bundle)


def test_date_filter_does_not_recompute_the_prior_month(bundle):
    rows=select_rows(bundle,'2025-03-01','2025-03-01')
    cpi=latest(rows,'CPIAUCSL')
    assert len(rows)==3 and cpi['previous_period']=='2025-02-01'
    assert cpi['previous_value'] is not None and cpi['change_percent'] is not None


def test_mixed_api_snapshots_are_not_displayed(bundle):
    responses=[bundle['metadata'],{'snapshot_id':bundle['metadata']['snapshot_id'],'indicators':bundle['indicators']}]
    for series in ('CPIAUCSL','UNRATE','FEDFUNDS'):
        rows=[row for row in bundle['observations'] if row['series_id']==series]
        responses.append({'snapshot_id':bundle['metadata']['snapshot_id'],'series_id':series,'count':24,'observations':rows})
    responses.append(bundle['metadata'])
    def factory(**kwargs):
        replies=iter(responses)
        transport=httpx.MockTransport(lambda request:httpx.Response(200,json=next(replies)))
        return httpx.Client(transport=transport,**kwargs)
    assert len(read_api('http://example.invalid',client_factory=factory)['observations'])==72
    responses[1]['snapshot_id']='new-snapshot'
    with pytest.raises(DashboardDataError,match='new snapshot'):
        read_api('http://example.invalid',client_factory=factory)


def test_api_failure_does_not_silently_become_demo():
    transport=httpx.MockTransport(lambda request:httpx.Response(503,json={'detail':'unavailable'}))
    factory=lambda **kwargs:httpx.Client(transport=transport,**kwargs)
    with pytest.raises(DashboardDataError,match='no demo fallback'):
        read_api('http://example.invalid',client_factory=factory)


def test_public_export_excludes_internal_fields(bundle):
    bundle['metadata']['private_path']='/private/example'
    bundle['observations'][0]['response_path']='/Volumes/private/example'
    bundle['observations'][0]['capture_id']='private-capture-reference'
    exported=presentation_export(bundle)
    text=json.dumps(exported)
    assert '/private' not in text and 'response_path' not in text and 'capture_id' not in text
    assert exported['observations'][0]['value']==bundle['observations'][0]['value']


def test_dashboard_renders_and_filters_without_replacing_missing_values(monkeypatch,bundle):
    monkeypatch.delenv('ECONOMIC_DASHBOARD_API_URL',raising=False)
    monkeypatch.setattr('dashboard.data_access.read_published',lambda:deepcopy(bundle))
    app=AppTest.from_file(str(ROOT/'dashboard/app.py'),default_timeout=20).run()
    assert not app.exception
    assert len(app.metric)==3 and 'SYNTHETIC DEMO' in app.warning[0].value
    assert len(app.get('vega_lite_chart'))==4
    app.select_slider[0].set_value(('2025-03-01','2025-03-01')).run()
    assert not app.exception and any('1 months per series' in item.value for item in app.caption)
