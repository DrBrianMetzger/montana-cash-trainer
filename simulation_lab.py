"""MCT Simulation Lab milestone 2: opponent-aware preflop play.

Intentionally does not claim full-hand simulation, validated EV, or true HUD frequencies.
Standalone module; existing MCT navigation calls render_simulation_lab().
"""
import json
import random
from datetime import datetime, timezone
import streamlit as st

from helena_bot import HelenaLimpCaller

POSITIONS = ('UTG', 'HJ', 'CO', 'BTN', 'SB', 'BB')
RANKS = '23456789TJQKA'
SUITS = 'shdc'
PROFILES = {
    'Helena limp-caller · tighter': 'tighter',
    'Helena limp-caller · baseline': 'baseline',
    'Helena limp-caller · stickier': 'stickier',
}

def _pct(n, d):
    return f'{100*n/d:.1f}%' if d else '—'

def _card(c):
    return c[0] + {'s':'♠','h':'♥','d':'♦','c':'♣'}[c[1]]

def make_spot(depth=30, profile='baseline', seed=None, game_type='Tournament'):
    """Generate one decision opportunity, not a fully dealt hand.

    Forced blinds 0.5/1 and one BB ante in tournaments. The profile is applied
    to the HJ limp opportunity. All probabilities are illustrative assumptions.
    """
    rng = random.Random(seed) if seed is not None else random.Random()
    deck = [r+s for r in RANKS for s in SUITS]
    rng.shuffle(deck)
    hero = rng.choice(('CO','BTN','SB','BB'))
    villain = 'HJ'
    ante = 1.0 if game_type == 'Tournament' else 0.0
    pot = 1.5 + ante
    # The limper is only generated when hero acts after HJ.
    bot = HelenaLimpCaller(profile)
    limp = rng.random() < bot.limp_probability
    history = ['SB posts 0.5 BB', 'BB posts 1 BB']
    if ante: history.append('BB posts 1 BB ante')
    history.append('UTG folds')
    if limp:
        pot += 1.0
        history.append('HJ limps 1 BB')
    else:
        history.append('HJ folds')
    for p in ('CO','BTN'):
        if p == hero: break
        history.append(f'{p} folds')
    if hero == 'SB': to_call = 0.5
    elif hero == 'BB': to_call = 0.0 if not limp else 0.0
    else: to_call = 1.0
    # A BB hero can check behind a limp; this is a free-option spot.
    cards = deck[:2]
    return dict(hand_id=datetime.now(timezone.utc).isoformat(), hero=hero,
                cards=cards, depth=depth, game_type=game_type, profile=profile,
                pot=pot, ante=ante, limp=limp, to_call=to_call, history=history,
                complete=False, result=None, response=None)

def resolve_spot(h, action, raise_to, rng=None):
    """Simulate *only* HJ's preflop response to hero's isolation raise.
    Returns a new result; no board, settlement, or equity is simulated.
    """
    rng = rng or random.Random()
    if action not in ('Fold','Call','Check','Raise'):
        raise ValueError('Unsupported action')
    if action == 'Check' and h['to_call'] != 0: raise ValueError('Cannot check facing a bet')
    if action == 'Call' and h['to_call'] <= 0: raise ValueError('No wager to call')
    if action == 'Raise':
        minimum = 2.0
        if raise_to is None or not minimum <= float(raise_to) <= h['depth']:
            raise ValueError('Invalid raise size')
    response = None
    if action == 'Raise' and h['limp']:
        # Bot uses existing MCT Helena persona implementation.
        bot = HelenaLimpCaller(h['profile'])
        # Dollar conversion assumes 1/2 cash or a 2-unit BB for relative sizing.
        result = bot.decide({'situation':'facing_isolation',
                             'raise_to':float(raise_to)*2,
                             'legal_actions':['Call','Fold'], 'rng':rng})
        response = result['action']
    return {'action':action, 'raise_to_bb':float(raise_to) if action=='Raise' else None,
            'opponent_response':response,
            'note':'Preflop response only; no flop or EV is simulated'}

def _record(h, result):
    action = result['action']
    voluntary = action in ('Call','Raise')
    # BB check is not VPIP. SB complete counts as VPIP.
    return {'hand_id':h['hand_id'], 'game_type':h['game_type'],
            'profile':h['profile'], 'position':h['hero'],
            'effective_stack_bb':h['depth'], 'limper_present':h['limp'],
            'action':action, 'raise_to_bb':result['raise_to_bb'],
            'opponent_response':result['opponent_response'],
            'vpip_sample':voluntary, 'pfr_sample':action=='Raise',
            'isolation_opportunity':h['limp'] and h['hero']!='BB',
            'isolation_raise':h['limp'] and action=='Raise',
            'source':'mct_simulation_milestone_2_assumption_based'}

def render_simulation_lab():
    st.header('♠ MCT Poker Simulation Lab')
    st.caption('Milestone 2 · Helena opponent-aware preflop practice · full-hand simulation is a future milestone')
    st.info('The Helena opponent can now limp and respond to isolation raises. Frequencies are ASSUMED, not measured. This module does not deal postflop streets, calculate EV, or estimate BB/100.')
    state_key='mct_sim_m2'
    if state_key not in st.session_state:
        st.session_state[state_key]={'hand':None,'records':[]}
    state=st.session_state[state_key]
    play,hud,experiments=st.tabs(['Play Poker','My HUD & Performance','Strategy Experiments'])
    with play:
        a,b,c=st.columns(3)
        game_type=a.selectbox('Game', ['Tournament','Cash'],key='m2_game')
        depths=[10,15,20,30,50,100,250] if game_type=='Tournament' else [30,50,100,150,200]
        depth=b.select_slider('Effective stack (BB)', options=depths, value=30 if game_type=='Tournament' else 100,key='m2_depth')
        label=c.selectbox('Opponent profile',list(PROFILES),index=1,key='m2_profile')
        profile=PROFILES[label]
        bot=HelenaLimpCaller(profile)
        st.caption(f'Assumed HJ limp frequency: {bot.limp_probability:.0%}. When facing an isolation raise, the model uses its size-dependent calling assumption. This is not a population estimate.')
        x,y=st.columns([2,1])
        if x.button('Deal new decision',type='primary',use_container_width=True,key='m2_deal'):
            state['hand']=make_spot(depth,profile,game_type=game_type)
            st.rerun()
        if y.button('Reset session stats',disabled=not state['records'],key='m2_reset'):
            state['records']=[]
            st.rerun()
        h=state['hand']
        if h:
            st.markdown('''<style>.mct-m2-felt{background:radial-gradient(ellipse,#21885f,#064a36);border:11px solid #273638;border-radius:45% / 38%;padding:27px 25px;color:white;text-align:center;box-shadow:inset 0 0 0 3px #a9c9b4}.mct-m2-seats{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:10px 0}.mct-m2-seat{background:#123d34;border:1px solid #a0b7aa;border-radius:11px;padding:11px 4px}.mct-m2-hero{border:3px solid #ffda64}.mct-m2-cards{font-size:28px;font-weight:800}</style>''',unsafe_allow_html=True)
            seats=[]
            for p in POSITIONS:
                role = 'YOU' if p==h['hero'] else ('Helena limp-caller' if p=='HJ' else 'Opponent')
                status = ' · LIMPED' if p=='HJ' and h['limp'] else (' · FOLDED' if p=='HJ' else '')
                seats.append(f'<div class="mct-m2-seat {"mct-m2-hero" if p==h["hero"] else ""}"><b>{p}</b><div>{role}{status}</div><small>{h["depth"]} BB start</small></div>')
            st.markdown('<div class="mct-m2-felt"><div class="mct-m2-seats">'+''.join(seats)+'</div><div>Preflop · Pot '+f'{h["pot"]:g} BB · To call {h["to_call"]:g} BB'+'</div><div class="mct-m2-cards">'+ ' '.join(map(_card,h['cards']))+'</div><b>Hero: '+h['hero']+'</b></div>',unsafe_allow_html=True)
            st.write('**Before your action:** '+' · '.join(h['history']))
            if not h['complete']:
                choices=['Check','Raise'] if h['to_call']==0 else ['Fold','Call','Raise']
                choice=st.radio('Your decision',choices,horizontal=True,key='m2_action')
                raise_to=None
                if choice=='Raise':
                    raise_to=st.number_input('Raise to (BB)',min_value=2.0,max_value=float(h['depth']),value=float(min(h['depth'],5.0 if h['limp'] else 3.0)),step=0.5,key='m2_raise')
                if st.button('Record decision',type='primary',key='m2_record'):
                    try:
                        result=resolve_spot(h,choice,raise_to)
                        h['result']=result
                        h['complete']=True
                        state['records'].append(_record(h,result))
                        st.rerun()
                    except ValueError as exc: st.error(str(exc))
            else:
                r=h['result']
                st.success('Recorded: '+r['action']+(f' to {r["raise_to_bb"]:g} BB' if r['raise_to_bb'] is not None else ''))
                if r['opponent_response']:
                    st.write('**Helena limp-caller responds:** '+r['opponent_response']+' (assumption-based simulation)')
                st.caption('No postflop play or EV grade is assigned. Deal another hand to continue.')
    with hud:
        records=state['records']; n=len(records)
        a,b,c,d=st.columns(4)
        a.metric('Sampled decisions',n)
        b.metric('VPIP (sample)',_pct(sum(r['vpip_sample'] for r in records),n))
        c.metric('PFR (sample)',_pct(sum(r['pfr_sample'] for r in records),n))
        opp=sum(r['isolation_opportunity'] for r in records)
        d.metric('Isolation raise',_pct(sum(r['isolation_raise'] for r in records),opp),help=f'{opp} qualifying isolation opportunities')
        st.warning('These percentages describe independently sampled decision spots, NOT standard HUD frequencies over continuously dealt hands. No persistent storage is enabled in this module.')
        if records:
            st.dataframe(records,use_container_width=True,hide_index=True)
            st.download_button('Download session JSON',json.dumps(records,indent=2),file_name='mct_simulation_m2.json',mime='application/json',key='m2_download')
    with experiments:
        st.write('**Helena isolation-raise research preview**')
        st.caption('The existing Monte Carlo experiment is a separate, simplified showdown-only proxy. It does not grade your decisions above or share a full-hand engine.')
        try:
            from helena_experiment_ui import render_helena_experiment
            render_helena_experiment()
        except ImportError:
            st.info('To enable the existing Monte Carlo experiment here, retain helena_experiment_ui.py and helena_isolation.py in your repository. The interactive trainer still works without them.')
