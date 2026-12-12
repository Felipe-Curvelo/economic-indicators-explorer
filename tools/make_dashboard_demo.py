"""Create a reproducible 24-month invented dashboard fixture; no network calls."""
from datetime import date
from decimal import Decimal
from pathlib import Path
import json

VALUES = {
    'CPIAUCSL': ['302.10','302.80','303.20','303.90','304.30','304.10','304.70','305.00','305.50','306.10','306.60','307.20',
                 '307.90','308.60','309.10','309.40','310.00','310.80','311.30','311.90','312.70','313.30','314.00','314.60'],
    'UNRATE': ['3.70','3.80','3.80','3.90','4.00','4.00','4.10','4.00','4.10','4.20','4.10','4.20',
               '4.20','4.10','4.20','4.30','4.20','4.30','4.40','4.30','4.40','4.40','4.30','4.30'],
    'FEDFUNDS': ['5.25','5.25','5.25','5.25','5.25','5.25','5.25','5.25','5.00','5.00','4.75','4.50',
                 '4.50','4.50','4.50','4.25','4.25','4.25','4.25','4.00','4.00','4.00','3.75','3.75'],
}
INFO = {
    'CPIAUCSL': ('Consumer price index','index_points','seasonally_adjusted','1982–1984=100'),
    'UNRATE': ('Unemployment rate','percent','seasonally_adjusted','Percent'),
    'FEDFUNDS': ('Federal funds rate','percent','not_seasonally_adjusted','Percent; monthly average'),
}


def make_bundle():
    periods=[date(2024+i//12,i%12+1,1).isoformat() for i in range(24)]
    rows=[];indicators=[]
    for series,values in VALUES.items():
        name,unit,adjustment,detail=INFO[series]
        indicators.append({'series_id':series,'name':name,'unit':unit,'seasonal_adjustment':adjustment,
                           'producer':'Synthetic design example','frequency':'monthly','unit_detail':detail,
                           'source_url':'https://fred.stlouisfed.org/series/'+series})
        for i,value in enumerate(values):
            previous=Decimal(values[i-1]) if i else None
            delta=Decimal(value)-previous if previous is not None else None
            percent=((Decimal(value)/previous-1)*100).quantize(Decimal('0.000001')) if previous else None
            rows.append({'series_id':series,'observation_period':periods[i], 'value':value,'unit':unit,
                         'seasonal_adjustment':adjustment,'row_status':'valid',
                         'previous_period':periods[i-1] if i else None,
                         'previous_value':str(previous) if previous is not None else None,
                         'change_index_points':str(delta) if series=='CPIAUCSL' and delta is not None else None,
                         'change_percent':str(percent) if series=='CPIAUCSL' and percent is not None else None,
                         'change_percentage_points':str(delta) if series!='CPIAUCSL' and delta is not None else None})
    return {'metadata':{'snapshot_id':'synthetic-dashboard-v1','data_kind':'synthetic_demo','row_count':72,
                         'earliest_observation_period':periods[0],'latest_observation_period':periods[-1],
                         'published_at':None,'exported_at':None,'dbt_built_at':None,
                         'latest_acquired_at':None,'source_publication_at':None},
            'indicators':indicators,'observations':rows}


if __name__=='__main__':
    path=Path(__file__).resolve().parents[1]/'dashboard/data/demo.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(make_bundle(),indent=2)+'\n',encoding='utf-8')
    print(f'Wrote 72 invented rows to {path}. Original nine-row release fixture unchanged.')