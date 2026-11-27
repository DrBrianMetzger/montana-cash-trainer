"""MCT mastery evidence dashboard, local hand-history browser, PokerBench sampler."""
from __future__ import annotations
import json
import streamlit as st
from hand_history import HandHistory
from mastery_engine import summarize,ATTRIBUTES,TRACKS
from pokerbench_adapter import load_sample,sample_question,normalize_action

@st.cache_resource
def ledger(): return HandHistory()

def _events():
    return [r['payload'] for r in ledger().rows() if isinstance(r['payload'],dict)]

def render_mastery_dashboard():
    st.header('📊 MCT Mastery & Hand Histories')
    st.caption('Evidence-aware coaching and benchmark tracking. No fabricated solver scores or EV.')
    store=ledger(); events=_events(); summary=summarize(events)
    tab1,tab2,tab3=st.tabs(['Six attributes','Hand history','PokerBench Challenge'])
    with tab1:
        track=st.selectbox('Assessment source',TRACKS)
        if track in ('Verified GTO','Modeled exploit'):
            st.info('Scores appear only when verified solver EV or a validated exploit model is supplied. Single-label PokerBench answers do not qualify.')
        for attr in ATTRIBUTES:
            m=summary[track][attr]
            a,b=st.columns([3,1])
            with a:
                st.write('**'+attr+'**')
                if m['score'] is None: st.caption('Not yet assessed')
                else: st.progress(m['score']/100, text=f"{m['score']:.1f}/100 · {m['decisions']} decisions")
            with b:
                st.caption('Evidence: '+('Developing' if m['decisions'] and not m['sufficient_evidence'] else ('20+ decisions' if m['sufficient_evidence'] else 'None')))
        st.caption('These are descriptive training scores, not statistically calibrated latent-skill estimates. A single decision can contribute to multiple attributes.')
    with tab2:
        rows=store.rows()
        st.metric('Recorded evidence events',len(rows))
        sources=sorted({r['source'] for r in rows})
        selected=st.selectbox('Source', ['All']+sources)
        filtered=[r for r in reversed(rows) if selected=='All' or r['source']==selected]
        st.dataframe([{'When (UTC)':r['created_utc'],'Source':r['source'],'Category':r['category'],
                       'Action':r['payload'].get('action',''),'Reference':r['payload'].get('reference_action',r['payload'].get('baseline','')),
                       'Track':r['payload'].get('track','')} for r in filtered[:500]],hide_index=True,use_container_width=True)
        with st.expander('Inspect selected hand or decision'):
            if filtered:
                i=st.number_input('Record number (newest first)',1,len(filtered),1)
                st.json(filtered[i-1])
        st.download_button('Download evidence backup',store.backup(),file_name='mct_evidence_backup.json',mime='application/json')
        up=st.file_uploader('Restore evidence backup',type=['json'],key='mct_evidence_restore')
        if up and st.button('Restore evidence'):
            try: st.success(f"Processed {store.restore(up.getvalue())} records");st.rerun()
            except (ValueError,TypeError,KeyError,json.JSONDecodeError) as exc:st.error(str(exc))
        st.warning('This evidence ledger is separate from the original MCT backup. Export both. Streamlit Community Cloud local SQLite storage may be temporary.')
    with tab3:
        st.caption('Upload a small CSV, JSON, or JSONL sample with instruction and output fields. Only single-label benchmark agreement is scored. Free-form scenario text is shown as text, not guessed into poker cards.')
        up=st.file_uploader('PokerBench sample',type=['csv','json','jsonl'],key='pb18_upload')
        if up and st.button('Load sample',key='pb18_load'):
            try:
                st.session_state['pb18_records']=load_sample(up.getvalue(),up.name)
                st.session_state['pb18_question']=sample_question(st.session_state['pb18_records'])
                st.session_state['pb18_result']=None
            except (ValueError,TypeError,KeyError,json.JSONDecodeError,UnicodeDecodeError) as exc: st.error(str(exc))
        records=st.session_state.get('pb18_records',[])
        if records:
            st.caption(f'{len(records)} usable records loaded for this browser session')
            if 'pb18_question' not in st.session_state: st.session_state['pb18_question']=sample_question(records)
            q=st.session_state['pb18_question']
            st.text_area('Decision situation',q['instruction'],height=210,disabled=True)
            if st.session_state.get('pb18_result') is None:
                choices=['fold','check','call','bet','raise','all-in']
                c=st.columns(3)
                for i,action in enumerate(choices):
                    if c[i%3].button(action.title(),key='pb18_'+action,use_container_width=True):
                        agreed=action==q['action']
                        store.add('pokerbench',{'track':'Benchmark agreement','category':'PokerBench action prediction',
                            'action':action,'reference_action':q['reference'],'agreed':agreed,
                            'skills':{'Range Tracking':.5,'Hand Reading':.5},'instruction':q['instruction'],
                            'provenance':'PokerBench single-label benchmark; not solver frequency or EV'},
                            category='PokerBench action prediction')
                        st.session_state['pb18_result']=action;st.rerun()
            else:
                st.write('Your action:',st.session_state['pb18_result'])
                st.write('Dataset reference:',q['reference'])
                st.caption('Action-class agreement only. A bet or raise size is not evaluated; alternative legal actions and mixed strategies are unknown.')
                if st.button('Next random benchmark question'):
                    st.session_state['pb18_question']=sample_question(records)
                    st.session_state['pb18_result']=None
                    st.rerun()
