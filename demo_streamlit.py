"""Optional stand-alone policy demo: streamlit run demo_streamlit.py"""
import random
import streamlit as st
from helena_bots import PROFILES, DecisionContext, decide
st.set_page_config(page_title='MCT Helena Bot Lab',layout='wide')
st.title('MCT 3C.1 | Helena Behavioral Bot Lab')
st.caption('Standalone policy demonstration; not the full-hand simulator or existing green table.')
name=st.selectbox('Opponent',list(PROFILES),format_func=lambda k:PROFILES[k].display_name)
p=PROFILES[name]
st.write('**Observed:**','; '.join(p.evidence) or 'No individual observations')
st.write('**Assumptions:**','; '.join(p.assumptions))
cols=st.columns(4)
h1=cols[0].text_input('Hole card 1','Ah'); h2=cols[1].text_input('Hole card 2','Kd')
board=cols[2].text_input('Board (space separated; blank preflop)','')
position=cols[3].selectbox('Position',['UTG','MP','HJ','CO','BTN','SB','BB'])
cols=st.columns(4)
pot=cols[0].number_input('Pot ($)',min_value=0.0,value=3.0,step=1.0)
to_call=cols[1].number_input('To call ($)',min_value=0.0,value=0.0,step=1.0)
stack=cols[2].number_input('Remaining stack ($)',min_value=0.0,value=200.0,step=1.0)
eff=cols[3].number_input('Effective stack ($)',min_value=0.0,value=200.0,step=1.0)
legal=st.multiselect('Legal actions supplied by hand engine',['fold','check','call','bet','raise'],default=['check','raise'])
if st.button('Run bot decision'):
    try:
        ctx=DecisionContext(hole=(h1.strip(),h2.strip()),board=tuple(board.split()),position=position,pot=pot,
                            to_call=to_call,stack=stack,effective_stack=eff,legal_actions=tuple(legal))
        d=decide(p,ctx,random.Random())
        st.success(f'{d.action.upper()}' + (f' to ${d.amount:.2f}' if d.amount is not None else ''))
        st.write('**Why:**',d.reason)
        st.code(d.rule)
        st.info('Policy recommendation only. No chips, cards, pots or histories are changed.')
    except Exception as exc: st.error(str(exc))
