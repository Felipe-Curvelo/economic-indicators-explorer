"""Selection/formatting only; economic formulas stay in dbt."""
from decimal import Decimal
import pandas as pd
from dashboard.data_access import NUMBERS


def months(bundle):
    return sorted({row['observation_period'] for row in bundle['observations']})


def select_rows(bundle,start,end):
    return [row for row in bundle['observations'] if start<=row['observation_period']<=end]


def latest(rows,series):
    ordered=sorted((row for row in rows if row['series_id']==series),key=lambda row:row['observation_period'])
    return ordered[-1] if ordered else None


def display_number(value,suffix='',*,signed=False):
    if value is None:return 'Not available'
    number=Decimal(value)
    return f'{number:+,.2f}{suffix}' if signed else f'{number:,.2f}{suffix}'


def chart_frame(rows,series):
    selected=sorted((row for row in rows if row['series_id']==series),key=lambda row:row['observation_period'])
    frame=pd.DataFrame(selected)
    frame['observation_period']=pd.to_datetime(frame['observation_period'])
    # Float conversion is display-only. Original decimal strings remain intact.
    for key in NUMBERS:
        frame[key]=[float(Decimal(value)) if value is not None else float('nan') for value in frame[key]]
    return frame