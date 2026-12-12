"""Load one coherent presentation snapshot; never fetch FRED or run dbt."""
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
import json
import httpx

ROOT=Path(__file__).resolve().parent
SERIES=('CPIAUCSL','UNRATE','FEDFUNDS')
NUMBERS=('value','previous_value','change_index_points','change_percent','change_percentage_points')
ROW_FIELDS=('series_id','observation_period','value','unit','seasonal_adjustment','row_status',
            'previous_period','previous_value','change_index_points','change_percent','change_percentage_points')
META_FIELDS=('snapshot_id','data_kind','row_count','earliest_observation_period','latest_observation_period',
             'published_at','exported_at','dbt_built_at','latest_acquired_at','source_publication_at','dashboard_exported_at')
INFO_FIELDS=('series_id','name','unit','seasonal_adjustment','producer','frequency','unit_detail','source_url')


class DashboardDataError(ValueError):
    pass


def validate_bundle(bundle):
    try:
        metadata=bundle['metadata'];rows=bundle['observations'];indicators=bundle['indicators']
        if metadata['data_kind'] not in ('synthetic_demo','fred_acquisition'):
            raise DashboardDataError('Unknown dataset type.')
        if not metadata['snapshot_id'] or type(metadata['row_count']) is not int:
            raise DashboardDataError('Snapshot metadata is missing.')
        if not isinstance(rows,list) or len(rows)!=metadata['row_count'] or not 3<=len(rows)<=72:
            raise DashboardDataError('The snapshot row count is inconsistent.')
        if len(indicators)!=3 or {item['series_id'] for item in indicators}!=set(SERIES):
            raise DashboardDataError('Expected the three agreed indicators.')
        seen=set();periods={series:set() for series in SERIES}
        for row in rows:
            if not set(ROW_FIELDS).issubset(row):
                raise DashboardDataError('Observation fields differ from the API contract.')
            series=row['series_id'];period=date.fromisoformat(row['observation_period'])
            if series not in SERIES or period.day!=1 or period.isoformat()!=row['observation_period']:
                raise DashboardDataError('Unexpected series or reference month.')
            key=(series,period)
            if key in seen:raise DashboardDataError('Duplicate series/month in the response.')
            seen.add(key);periods[series].add(period)
            expected_unit='index_points' if series=='CPIAUCSL' else 'percent'
            if row['unit']!=expected_unit:raise DashboardDataError('Unexpected measurement unit.')
            if row['row_status'] not in ('valid','missing_value'):
                raise DashboardDataError('Unsupported observation quality status.')
            if (row['row_status']=='valid')!=(row['value'] is not None):
                raise DashboardDataError('Observation value/status disagree.')
            for field in NUMBERS:
                number=row.get(field)
                if number is not None and (not isinstance(number,str) or not Decimal(number).is_finite()):
                    raise DashboardDataError('Expected finite decimal strings or NULL.')
        common=periods['CPIAUCSL']
        if not common or any(values!=common for values in periods.values()):
            raise DashboardDataError('The indicators have different coverage.')
        first,last=min(common),max(common)
        count=(last.year-first.year)*12+last.month-first.month+1
        if len(common)!=count or count>24:
            raise DashboardDataError('Expected a complete window of at most 24 months.')
        if metadata['earliest_observation_period']!=first.isoformat() or metadata['latest_observation_period']!=last.isoformat():
            raise DashboardDataError('Coverage metadata differs from the observations.')
    except (KeyError,TypeError,ValueError,InvalidOperation) as error:
        if isinstance(error,DashboardDataError):raise
        raise DashboardDataError('The source response does not match the dashboard contract.') from error
    return bundle


def read_published():
    try:
        settings=json.loads((ROOT/'settings.json').read_text(encoding='utf-8'))
        name=settings['bundle_file']
        if name not in ('demo.json','published.json'):
            raise DashboardDataError('Choose demo.json or published.json in dashboard/settings.json.')
        bundle=json.loads((ROOT/'data'/name).read_text(encoding='utf-8'))
    except (OSError,KeyError,json.JSONDecodeError) as error:
        raise DashboardDataError('Published dashboard data is unavailable. Check settings.json and the data file.') from error
    return validate_bundle(bundle)


def read_api(base_url, *, client_factory=httpx.Client):
    # Only request a consumer API. This module never handles FRED/Databricks keys.
    try:
        with client_factory(base_url=base_url.rstrip('/')+'/',timeout=10,follow_redirects=False) as client:
            def get(path):
                response=client.get(path);response.raise_for_status();return response.json()
            before=get('data-status')
            discovery=get('indicators')
            replies=[get(f'indicators/{series}/observations') for series in SERIES]
            after=get('data-status')
        ids=[before['snapshot_id'],discovery['snapshot_id'],after['snapshot_id']]+[r['snapshot_id'] for r in replies]
        if len(set(ids))!=1:
            raise DashboardDataError('A new snapshot was published while loading. Click Refresh data and try again.')
        rows=[]
        for series,reply in zip(SERIES,replies):
            if reply['series_id']!=series or reply['count']!=len(reply['observations']):
                raise DashboardDataError('Observation response identity/count differs.')
            rows += [{**row,'series_id':series} for row in reply['observations']]
        before['data_kind']=before.get('data_kind','fred_acquisition')
        return validate_bundle({'metadata':before,'indicators':discovery['indicators'],'observations':rows})
    except (httpx.HTTPError,KeyError,TypeError,json.JSONDecodeError) as error:
        raise DashboardDataError('Cannot load the API snapshot. Check the FastAPI terminal and API URL; no demo fallback was used.') from error


def presentation_export(bundle):
    """Remove internal/extra fields; keep already-computed Gold values."""
    validate_bundle(bundle)
    return {'metadata':{key:bundle['metadata'].get(key) for key in META_FIELDS},
            'indicators':[{key:item.get(key) for key in INFO_FIELDS} for item in bundle['indicators']],
            'observations':[{key:row.get(key) for key in ROW_FIELDS} for row in bundle['observations']]}