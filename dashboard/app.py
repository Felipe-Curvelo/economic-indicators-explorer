"""Streamlit consumer of the released data product."""
from pathlib import Path
import sys
import os

# Streamlit runs this file as a script; make the repository package importable.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import altair as alt
import streamlit as st
from dashboard.data_access import DashboardDataError,read_api,read_published
from dashboard.presentation import months,select_rows,latest,display_number,chart_frame

st.set_page_config(page_title='Economic Indicators Explorer',page_icon='📈',layout='wide')


@st.cache_data(ttl=60,show_spinner=False)
def load_data(source,base_url):
    return read_api(base_url) if source=='Local API' else read_published()


def chart(rows,series,field,color,y_title,*,bars=False):
    frame=chart_frame(rows,series)
    base=alt.Chart(frame).encode(
        x=alt.X('observation_period:T',title=None,axis=alt.Axis(format='%b %Y',labelAngle=0,tickCount=5)),
        y=alt.Y(f'{field}:Q',title=y_title,scale=alt.Scale(zero=bars or series!='CPIAUCSL')),
        tooltip=[alt.Tooltip('observation_period:T',title='Reference month',format='%b %Y'),
                 alt.Tooltip(f'{field}:Q',title=y_title,format='.2f')],
    )
    points=alt.OverlayMarkDef(color=color,filled=True,size=25)
    marks=base.mark_bar(color=color) if bars else base.mark_line(color=color,point=points,strokeWidth=2.5,invalid='break-paths-show-domains')
    st.altair_chart(marks.properties(height=235),width='stretch',theme=None)


def run():
    st.title('Economic Indicators Explorer')
    st.caption('Prices, employment and policy rates • monthly U.S. indicators')
    api_url=os.environ.get('ECONOMIC_DASHBOARD_API_URL','').strip()
    with st.sidebar:
        st.header('Explore the data')
        choices=['Published snapshot']+(['Local API'] if api_url else [])
        source=st.selectbox('Data source',choices)
        if st.button('Refresh data'):
            load_data.clear()
        st.caption('One coherent serving snapshot per refresh. Cached for at most 60 seconds.')
    try:
        bundle=load_data(source,api_url)
    except DashboardDataError as error:
        st.error(str(error));st.stop()
    metadata=bundle['metadata']
    synthetic=metadata['data_kind']=='synthetic_demo'
    if synthetic:
        st.warning('SYNTHETIC DEMO • Every number shown is invented. This is not official economic data.')
    else:
        st.info('HISTORICAL FRED DATA • Reference months describe the economy; publication time describes this pipeline.')
    options=months(bundle)
    with st.sidebar:
        start,end=st.select_slider('Reference months',options=options,value=(options[0],options[-1]))
        st.caption('Monthly comparisons use the preceding calendar month from Gold, even when it is outside your selected display window.')
    rows=select_rows(bundle,start,end)
    st.caption(f'{start[:7]} — {end[:7]} · {len(rows)//3} months per series · {"Invented demo" if synthetic else "FRED via validated serving layer"}')
    a,b,c=st.columns(3)
    price=latest(rows,'CPIAUCSL');jobs=latest(rows,'UNRATE');policy=latest(rows,'FEDFUNDS')
    price_delta=None if price['change_percent'] is None else display_number(price['change_percent'],'% MoM',signed=True)
    jobs_delta=None if jobs['change_percentage_points'] is None else display_number(jobs['change_percentage_points'],' pp MoM',signed=True)
    policy_delta=None if policy['change_percentage_points'] is None else display_number(policy['change_percentage_points'],' pp MoM',signed=True)
    a.metric('Consumer price index',display_number(price['value']),delta=price_delta,delta_color='off')
    b.metric('Unemployment rate',display_number(jobs['value'],'%'),delta=jobs_delta,delta_color='off')
    c.metric('Federal funds rate',display_number(policy['value'],'%'),delta=policy_delta,delta_color='off')
    st.caption(f'Latest selected reference month: {end[:7]}. NULL means unavailable; it is never substituted with zero.')
    left,right=st.columns([1.4,1])
    with left:
        st.subheader('Consumer prices')
        st.caption('CPIAUCSL · index, 1982–1984=100 · seasonally adjusted · level axis may start above zero')
        chart(rows,'CPIAUCSL','value','#3368c8','Index points')
    with right:
        st.subheader('Monthly price change')
        st.caption('Change from previous calendar month · percent · not year-over-year inflation')
        chart(rows,'CPIAUCSL','change_percent','#d18b2c','Monthly change (%)',bars=True)
    left,right=st.columns(2)
    with left:
        st.subheader('Unemployment rate')
        st.caption('UNRATE · percent · seasonally adjusted')
        chart(rows,'UNRATE','value','#18877a','Percent')
    with right:
        st.subheader('Federal funds rate')
        st.caption('FEDFUNDS · percent · not seasonally adjusted · monthly average')
        chart(rows,'FEDFUNDS','value','#7960b2','Percent')
    with st.expander('Data and methodology'):
        st.write('Charts display existing Gold measures; the interface does not recalculate economic transformations or infer causation.')
        st.dataframe(bundle['indicators'],hide_index=True,width='stretch')
        st.dataframe(rows,hide_index=True,width='stretch')
    with st.expander('Snapshot and freshness'):
        st.write({'snapshot_id':metadata['snapshot_id'],'data_kind':metadata['data_kind'],
                  'full_snapshot_rows':metadata['row_count'],
                  'coverage':metadata['earliest_observation_period']+' → '+metadata['latest_observation_period'],
                  'acquired_at':metadata.get('latest_acquired_at'),'published_at':metadata.get('published_at'),
                  'dashboard_exported_at':metadata.get('dashboard_exported_at'),
                  'official_source_publication_time':metadata.get('source_publication_at')})
        st.caption('Publication is not source recency. Missing timestamps mean unknown, not current. Public snapshot refreshes only when a new approved file is committed.')
    st.caption('This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.')
    st.caption('Source metadata: FRED, U.S. Bureau of Labor Statistics and Board of Governors of the Federal Reserve System. Demo values are invented.')
    st.markdown('[FRED API terms](https://fred.stlouisfed.org/docs/api/terms_of_use.html) · [Project code](https://github.com/Felipe-Curvelo/economic-indicators-explorer)')


if __name__=='__main__':
    run()