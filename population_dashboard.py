"""MCT Population Comparison Dashboard. Streamlit-only, no new dependencies."""
from __future__ import annotations
import csv
import io
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
METRICS = [('VPIP','vpip_pct'), ('PFR','pfr_pct'), ('Postflop aggression factor','aggression_factor'), ('3-bet','three_bet_pct'), ('Flop c-bet','flop_cbet_pct'), ('Turn c-bet','turn_cbet_pct'), ('River c-bet','river_cbet_pct'), ('Check-raise','check_raise_pct')]
TEMPLATE = 'metric,context,value,observations,source_date,notes\nVPIP,8-handed,,,,\nPFR,8-handed,,,,\nPostflop aggression factor,8-handed,,,,\n3-bet,8-handed,,,,\nFlop c-bet,8-handed,,,,\n'

def _read_csv(path):
    if not path.exists(): return []
    with path.open(encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))

def _number(value):
    try: return float(value) if value is not None and str(value).strip() else None
    except (TypeError, ValueError): return None

def _fmt(value, percent=True):
    return '—' if value is None else (f'{value:.1f}%' if percent else f'{value:.2f}')

def _uploaded_rows(file):
    if file is None: return []
    try:
        rows = list(csv.DictReader(io.StringIO(file.getvalue().decode('utf-8-sig'))))
    except (UnicodeDecodeError, csv.Error):
        st.error('Unable to read CSV. Save as UTF-8 CSV.'); return []
    required = {'metric','context','value'}
    if not rows or not required.issubset(rows[0]):
        st.error('CSV needs metric, context and value columns. Download the template below.'); return []
    return rows

def render_population_dashboard():
    st.title('📊 Population Comparison Dashboard')
    st.caption('Montana Cash Game Trainer · measured historical population vs reported Pluribus HUD vs your live Helena observations')
    history = _read_csv(DATA/'historical_pool_stats.csv')
    pluribus = _read_csv(DATA/'pluribus_hud_reference.csv')
    if not history:
        st.error('Missing data/historical_pool_stats.csv. Upload the data folder included in the package.'); return

    left, right = st.columns([1,2])
    with left:
        table = st.selectbox('Historical table size', ['8-handed','6-max','7-handed','9-handed','All 6-9 handed'], index=0, key='pop_table_size')
    with right:
        st.info('The historical source is **2009 online poker**, not Helena live poker. Pluribus references are **community-reported**, not independently recalculated from the PHH files.')
    selected = next((r for r in history if r['group']==table and r['dimension'] in ('table','all')), None)
    if selected is None:
        st.error('The selected table-size record was not found.'); return
    st.markdown('### Historical population · verified calculation')
    a,b,c,d = st.columns(4)
    a.metric('VPIP',_fmt(_number(selected.get('vpip_pct'))))
    b.metric('PFR',_fmt(_number(selected.get('pfr_pct'))))
    c.metric('Postflop AF',_fmt(_number(selected.get('aggression_factor')),False))
    d.metric('Player-hand observations',f"{int(selected.get('player_hand_observations') or 0):,}")
    st.caption('Sample: 100,000 imported hands, 99,184 parsed and 816 rejected for blind issues. Percentages are player-hand weighted. Historical sample is not globally random.')

    st.markdown('### Helena live observations')
    st.write('Upload a CSV of **observed** Helena player-pool frequencies. This does not infer VPIP/PFR from your prediction accuracy or subjective opponent labels.')
    st.download_button('Download Helena observations template', TEMPLATE.encode(), 'helena_observations_template.csv', 'text/csv', key='pop_template')
    upload = st.file_uploader('Upload Helena observations CSV (optional)',type='csv',key='pop_helena_csv')
    helena = _uploaded_rows(upload)
    if upload is None: st.caption('No Helena measurement file loaded. Helena cells will remain blank, not estimated.')

    st.markdown('### Modern player-pool reference')
    modern_upload = st.file_uploader('Upload modern population benchmark CSV (optional; same template)',type='csv',key='pop_modern_csv')
    modern = _uploaded_rows(modern_upload)
    st.caption('Modern data must include its year, format, stake/rake context and provenance. No modern percentages are assumed.')

    def lookup(rows, metric, preferred_context=None):
        candidates = [r for r in rows if str(r.get('metric','')).strip().casefold()==metric.casefold() and _number(r.get('value')) is not None]
        if preferred_context:
            matched=[r for r in candidates if str(r.get('context','')).strip().casefold()==preferred_context.casefold()]
            if matched: return _number(matched[-1]['value']), matched[-1]
        return (_number(candidates[-1]['value']), candidates[-1]) if candidates else (None,None)

    pb = {r.get('metric','').strip().casefold():r for r in pluribus if r.get('context','').strip().casefold()=='overall'}
    rows=[]
    for label, key in METRICS:
        hist = _number(selected.get(key))
        if label=='Postflop aggression factor':
            # Reference CSV contains percentages only; no AF is supplied.
            pv=None
        else:
            p = pb.get(label.casefold().replace(' ','_')) or pb.get(label.casefold())
            pv=_number(p.get('value_pct')) if p else None
        hv,hr=lookup(helena,label,table)
        mv,mr=lookup(modern,label,table)
        pct=label!='Postflop aggression factor'
        rows.append({'Metric':label,'2009 online ('+table+')':_fmt(hist,pct),'Pluribus (reported)':_fmt(pv,pct),'Helena (observed)':_fmt(hv,pct),'Modern (uploaded)':_fmt(mv,pct)})
    st.markdown('### Side-by-side comparison')
    st.dataframe(rows,hide_index=True,use_container_width=True)

    st.markdown('### Preflop tendencies · VPIP vs PFR')
    chart=[]
    for label, historical_key in [('2009 '+table,selected)]:
        chart.append({'Population':label,'VPIP':_number(historical_key.get('vpip_pct')),'PFR':_number(historical_key.get('pfr_pct'))})
    pvp=_number(pb.get('vpip',{}).get('value_pct'))
    ppr=_number(pb.get('pfr',{}).get('value_pct'))
    if pvp is not None and ppr is not None: chart.append({'Population':'Pluribus (reported)','VPIP':pvp,'PFR':ppr})
    for label,rs in [('Helena (observed)',helena),('Modern (uploaded)',modern)]:
        v,_=lookup(rs,'VPIP',table); r,_=lookup(rs,'PFR',table)
        if v is not None and r is not None: chart.append({'Population':label,'VPIP':v,'PFR':r})
    st.bar_chart(chart,x='Population',y=['VPIP','PFR'],y_label='Percent',stack=False)

    st.markdown('### Historical table-size breakdown')
    size_rows=[]
    for r in history:
        if r.get('dimension')=='table':
            size_rows.append({'Table':r['group'],'Observations':int(r.get('player_hand_observations') or 0),'VPIP (%)':_number(r.get('vpip_pct')),'PFR (%)':_number(r.get('pfr_pct')),'Postflop AF':_number(r.get('aggression_factor'))})
    st.dataframe(size_rows,hide_index=True,use_container_width=True)

    st.markdown('### Data quality and interpretation')
    st.warning('3-bet, c-bet, and check-raise statistics are intentionally **not calculated** from the 2009 sample yet. They require validated action replay and opportunity denominators. Missing values are not zeros.')
    st.caption('VPIP = voluntarily put money in preflop; PFR = preflop raise; AF = postflop bets plus raises divided by calls. Pluribus source CSV is a reference compilation, not audited raw-hand analysis. Table-size and rake differences limit direct comparison.')
    with st.expander('Inspect Pluribus reference source and provenance'):
        st.dataframe(pluribus,hide_index=True,use_container_width=True)
    with st.expander('Inspect uploaded Helena/modern observations'):
        st.dataframe(helena if helena else [],hide_index=True,use_container_width=True)
        st.dataframe(modern if modern else [],hide_index=True,use_container_width=True)
    st.download_button('Download calculated historical pool CSV',(DATA/'historical_pool_stats.csv').read_bytes(),'historical_pool_stats.csv','text/csv',key='pop_history_download')
