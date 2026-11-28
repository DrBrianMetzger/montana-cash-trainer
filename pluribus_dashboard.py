"""Streamlit dashboard for historical Pluribus prediction accuracy."""
import csv
import io
import json
import streamlit as st
from pluribus_metrics import summarize, weak_street, confusion_matrix, mistake_insight, recent_agreement
from pluribus_coaching import render_coaching
from pluribus_library import fetch_hand
import re


def render_pluribus_dashboard(db=None):
    st.header('📊 Pluribus Coaching Dashboard · v2.9')
    st.caption('Historical-action prediction accuracy — not GTO accuracy, EV, or win rate.')
    rows=[]
    if db is not None:
        try:
            rows=[dict(r) for r in db.rows('pluribus_predictions')]
            context_by_id={}
            for decision in db.rows('decisions'):
                try: context_by_id[decision['id']]=json.loads(decision.get('context') or '{}')
                except (ValueError,TypeError): continue
            for row in rows:
                context=context_by_id.get(row.get('decision_id'),{})
                if isinstance(context,dict):
                    for field in ('confidence','position','spot','opponent_position','action_index','path'):
                        if field in context:row[field]=context[field]
        except (AttributeError, ValueError):
            pass
    # Database entries can be incomplete or stale; session records take precedence.
    seen={r.get('hand_key') for r in rows if r.get('hand_key')}
    for key,r in st.session_state.get('pb_results',{}).items():
        if key not in seen:
            rows.append(dict(r,hand_key=key))
    m=summarize(rows)
    total=m['overall']
    a,b,c=st.columns(3)
    a.metric('Predictions',total['n'])
    b.metric('Correct',total['hits'])
    c.metric('Action agreement',f"{total['accuracy']}%" if total['accuracy'] is not None else '—')
    if total['n']:
        st.metric('Most recent 30 predictions',f"{recent_agreement(rows)['accuracy']}%")
        lo,hi=total['ci95']
        st.caption(f'Approximate 95% Wilson interval: {lo}–{hi}%. Repeated decisions from the same hand are correlated; interpret cautiously.')
    else:
        st.info('Complete predictions in Pluribus Decision Lab to populate this dashboard.')
        return
    st.subheader('Review a recorded decision')
    st.caption('Open coaching for the actual hand and decision. The selected hand is fetched on demand from the public Pluribus dataset when available.')
    reviewable=[]
    for r in reversed(rows):
        if r.get('guess')==r.get('actual'):continue
        key=str(r.get('hand_key') or '')
        path=r.get('path') or ''
        if not path:
            match=re.search(r'Pluribus (\d+/\d+\.phh)',key)
            if match:path=match.group(1)
        at=r.get('action_index')
        if at is None:
            try:at=int(key.rsplit('|',1)[-1])
            except (ValueError,TypeError):continue
        if re.fullmatch(r'\d+/\d+\.phh',str(path)):
            reviewable.append((r,str(path),int(at)))
    if reviewable:
        choices=list(range(min(30,len(reviewable))))
        selected=st.selectbox('Missed decision',choices,format_func=lambda i:
            f'{reviewable[i][1]} · {reviewable[i][0].get("street","?")} · predicted {reviewable[i][0].get("guess","?")} / recorded {reviewable[i][0].get("actual","?")}',key='pb_dashboard_review')
        if st.button('♠ Review this decision',key='pb_dashboard_open_coaching'):
            st.session_state.pb_dashboard_coach_selected=selected
        active=st.session_state.get('pb_dashboard_coach_selected')
        if active in choices:
            r,path,at=reviewable[active]
            try:
                hand=fetch_hand(path)
                seat=hand['players'].index('Pluribus')
                bb=max(float(x) for x in hand['blinds_or_straddles'] if float(x)>0)
                with st.expander('Decision-specific coaching',expanded=True):
                    render_coaching(hand,seat,at,bb,r.get('guess'),r.get('actual'),r.get('position'),key='pb_dashboard_coach')
            except (ValueError,KeyError,OSError,TimeoutError) as exc:
                st.warning(f'Hand could not be loaded for coaching: {exc}')
    else:
        st.caption('No missed decisions with a retrievable historical hand reference yet. New predictions will include links automatically.')
    st.subheader('Performance by street')
    street_rows=[{'Street':s,'Decisions':x['n'],'Correct':x['hits'],'Accuracy (%)':x['accuracy']} for s,x in m['by_street'].items()]
    st.dataframe(street_rows,hide_index=True,use_container_width=True)
    st.subheader('Performance by recorded action')
    action_rows=[{'Pluribus action':s,'Decisions':x['n'],'Correct':x['hits'],'Accuracy (%)':x['accuracy']} for s,x in m['by_actual_action'].items()]
    st.dataframe(action_rows,hide_index=True,use_container_width=True)
    weak=weak_street(m)
    if weak: st.info(f'Practice suggestion: focus on {weak.lower()} decisions. This is your lowest-agreement street with at least five recorded predictions.')
    st.subheader('Prediction error patterns')
    if total['n'] < 20:
        st.info(f'Only {total["n"]} predictions recorded. Directional leak conclusions are withheld until at least 20 observations; use the hand-level coaching below.')
    else:
        st.info(mistake_insight(rows))
    cm=confusion_matrix(rows)
    st.caption('Rows are your predictions; columns are the recorded Pluribus actions.')
    st.dataframe([{'Your prediction':guess, **{actual:cm[guess][actual] for actual in cm[guess]}} for guess in cm],hide_index=True,use_container_width=True)
    st.subheader('Confidence calibration')
    calibrated=[dict(Confidence=i,Predictions=x['n'],**{'Accuracy (%)':x['accuracy']}) for i,x in m['by_confidence'].items()]
    st.dataframe(calibrated,hide_index=True,use_container_width=True)
    if not any(x['n'] for x in m['by_confidence'].values()):
        st.caption('Confidence calibration begins with new v1.9 predictions. Older records did not capture confidence.')
    st.caption('Confidence is self-reported. High-confidence mismatches are review priorities, not proof of bad poker decisions.')
    st.download_button('Export prediction records (JSON)',json.dumps(rows,indent=2),file_name='pluribus_prediction_records.json',mime='application/json')
    st.caption('The six MCT mastery attributes must not receive verified GTO or exploit scores from historical Pluribus action agreement alone.')
