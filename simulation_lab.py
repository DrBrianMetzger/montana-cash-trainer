"""Isolated first milestone: six-max 30BB tournament preflop simulation.

This is deliberately NOT a full-hand engine: no board, showdown, or EV claims.
Tracks observed hero preflop actions and exports a session JSON.
"""
import json
import random
from datetime import datetime, timezone
import streamlit as st

POSITIONS = ['UTG', 'HJ', 'CO', 'BTN', 'SB', 'BB']
RANKS = '23456789TJQKA'
SUITS = 'shdc'

def new_hand(depth=30):
    deck = [r+s for r in RANKS for s in SUITS]
    random.shuffle(deck)
    hero_position = random.choice(POSITIONS)
    # A new hand is an independent decision drill, not a continuing tournament.
    seats = {p: {'stack':depth, 'cards':deck[2*i:2*i+2]} for i,p in enumerate(POSITIONS)}
    return {'hero_position':hero_position,'hero_cards':seats[hero_position]['cards'],
            'depth':depth,'pot':2.5,'to_call':0.0,'open_position':None,
            'open_size':None,'seats':seats,'complete':False,'action':None,
            'ante':1.0,'history':['Blinds 0.5 / 1 BB; BB ante 1 BB'],
            'hand_id':datetime.now(timezone.utc).isoformat()}

def _prehero(h):
    """Generate an explicit, simplified preflop spot before hero acts."""
    hp = POSITIONS.index(h['hero_position'])
    for p in POSITIONS[:hp]:
        if p in ('SB','BB'): continue
        # One open maximum; conservative toy ranges, not calibrated population stats.
        if h['open_position'] is None and random.random()<0.23:
            h['open_position']=p
            h['open_size']=2.5
            h['pot']+=2.5
            h['history'].append(f'{p} opens to 2.5 BB')
        else:
            h['history'].append(f'{p} folds')
    if h['hero_position']=='BB':
        h['to_call']=(h['open_size'] or 1.0)-1.0
    elif h['hero_position']=='SB':
        h['to_call']=(h['open_size'] or 1.0)-0.5
    else:
        h['to_call']=h['open_size'] or 1.0
    h['to_call']=round(max(0,h['to_call']),2)
    return h

def _record(h,action,raise_to,records):
    if h['complete']: return
    facing_open = h['open_position'] is not None
    vpip = action in ('Call','Raise')
    pfr = action=='Raise'
    threebet = pfr and facing_open
    records.append({'hand_id':h['hand_id'],'position':h['hero_position'],
                    'effective_stack_bb':h['depth'],'facing_open':facing_open,
                    'action':action,'raise_to_bb':raise_to if pfr else None,
                    'vpip':vpip,'pfr':pfr,'threebet':threebet,
                    'opportunity_3bet':facing_open,'source':'mct_simulation_preflop_v1'})
    h['action']=action;h['complete']=True
    h['history'].append(f"Hero ({h['hero_position']}) {action.lower()}"+(f' to {raise_to:g} BB' if pfr else ''))

def _pct(n,d): return f'{100*n/d:.1f}%' if d else '—'

def render_simulation_lab():
    st.header('♠ MCT Poker Simulation Lab')
    st.caption('Milestone 1 · six-max tournament preflop decisions · not yet a full-hand simulator')
    st.info('This initial release measures your preflop tendencies. It does not yet deal flops, model opponents through showdown, calculate EV, or estimate win rate. Opponent opens are illustrative, not calibrated.')
    key='mct_sim_v1'
    if key not in st.session_state:
        st.session_state[key]={'hand':None,'records':[]}
    s=st.session_state[key]
    depth=st.select_slider('Effective stack (BB)',options=[10,15,20,30,50],value=30,key='mct_sim_depth')
    a,b=st.columns([1,2])
    if a.button('Deal new decision',type='primary',use_container_width=True):
        s['hand']=_prehero(new_hand(depth));st.rerun()
    if b.button('Reset session stats',disabled=not s['records']):
        s['records']=[];st.rerun()
    h=s['hand']
    if h:
        cards=h['hero_cards']
        def pretty(card):return card[0]+{'s':'♠','h':'♥','d':'♦','c':'♣'}[card[1]]
        st.markdown('''<style>.mct-sim-felt{border:12px solid #273238;border-radius:48% / 43%;background:radial-gradient(ellipse,#23835b,#0b4834);padding:34px 25px;min-height:290px;color:white;text-align:center;box-shadow:inset 0 0 0 3px #a5c6ad}.mct-sim-seats{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin:12px 0}.mct-sim-seat{border:1px solid #8bb29f;background:#143a33;border-radius:12px;padding:10px 3px}.mct-sim-hero{border:3px solid #f8c85b}.mct-sim-cards{font-size:30px;font-weight:800}</style>''',unsafe_allow_html=True)
        seats=''.join(f'<div class="mct-sim-seat {"mct-sim-hero" if p==h["hero_position"] else ""}"><b>{p}</b><div>{"YOU" if p==h["hero_position"] else "Opponent"}</div><small>{h["depth"]} BB start</small></div>' for p in POSITIONS)
        st.markdown(f'<div class="mct-sim-felt"><div class="mct-sim-seats">{seats}</div><div>Pot: {h["pot"]:g} BB · To call: {h["to_call"]:g} BB</div><div class="mct-sim-cards">{pretty(cards[0])} {pretty(cards[1])}</div><b>{h["hero_position"]} · {h["depth"]} BB</b></div>',unsafe_allow_html=True)
        st.write('**Action before you:** '+ ' · '.join(h['history'][1:]) if len(h['history'])>1 else '**Action before you:** Unopened pot')
        if not h['complete']:
            actions=['Fold','Call','Raise'] if h['to_call']>0 else ['Check','Raise']
            action=st.radio('Your decision',actions,horizontal=True,key='mct_sim_action')
            raise_to=None
            if action=='Raise':
                minimum=max(2.0,2*(h['open_size'] or 1.0))
                raise_to=st.number_input('Raise to (BB)',min_value=float(minimum),max_value=float(h['depth']),value=float(min(h['depth'],max(minimum,3*(h['open_size'] or 1.0)))),step=0.5,key='mct_sim_raise')
            if st.button('Record decision',type='primary'):
                _record(h,action,raise_to,s['records']);st.rerun()
        else:
            st.success('Decision recorded. Deal another hand to continue.')
            st.caption('No solver grade is assigned; this is a behavioral observation.')
    records=s['records'];n=len(records)
    st.subheader('Your preflop HUD · this session')
    a,b,c,d=st.columns(4)
    a.metric('Hands',n)
    b.metric('VPIP',_pct(sum(x['vpip'] for x in records),n))
    c.metric('PFR',_pct(sum(x['pfr'] for x in records),n))
    opp=sum(x['opportunity_3bet'] for x in records)
    d.metric('3-bet',_pct(sum(x['threebet'] for x in records),opp),help=f'{opp} observed 3-bet opportunities')
    st.caption('VPIP/PFR are based on independent sampled preflop decision spots; they are not yet equivalent to HUD frequencies from continuously dealt full hands. No persistent database write is implemented in this milestone.')
    if records:
        st.dataframe(records,use_container_width=True,hide_index=True)
        st.download_button('Download simulation session (JSON)',json.dumps(records,indent=2),file_name='mct_simulation_preflop_session.json',mime='application/json')
