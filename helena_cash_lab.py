"""Helena Cash Lab v1.0: explicitly synthetic/curated low-stakes decision training.

No solver output, empirical pool frequency, or simulated EV is asserted.
"""
from __future__ import annotations
import html
import json
import random
import re
import streamlit as st
from helena_course import LESSONS, scenario, a4_scenario
from training_db import uid
from poker_positions import SIX_MAX_PREFLOP, canonical_position

POSITIONS = SIX_MAX_PREFLOP
SEATS=((50,9),(80,23),(80,77),(50,91),(20,77),(20,23))
SUITS={'♠':'#202a33','♣':'#202a33','♥':'#b42335','♦':'#b42335'}
PROFILES={
 'Social caller':{'vpip':48,'pfr':11,'bluff':9,'description':'Loose preflop; calls too widely; passive aggression (assumed).'},
 'Passive recreational':{'vpip':35,'pfr':9,'bluff':5,'description':'Limp/call-heavy, large bets skew toward value (assumed).'},
 'Fit-or-fold':{'vpip':30,'pfr':14,'bluff':8,'description':'Continues mainly when connected to the board (assumed).'},
 'Tight recreational':{'vpip':18,'pfr':13,'bluff':6,'description':'Narrow starting ranges, strength-heavy large bets (assumed).'},
 'Loose aggressive':{'vpip':42,'pfr':31,'bluff':30,'description':'More bets and bluffs, including multi-street aggression (assumed).'},
 'Helena value-heavy':{'vpip':32,'pfr':14,'bluff':6,'description':'Local working hypothesis: calls too much, rarely bluffs big turns/rivers.'},
}

def _cards(raw):
    result=[]
    for rank,suit in re.findall(r'([2-9TJQKA])([♠♥♦♣])',raw or ''):
        result.append(f'<span class="hl-card" style="color:{SUITS[suit]}">{rank}{suit}</span>')
    return ''.join(result)

def _esc(value): return html.escape(str(value))

def _table(s,profile):
    """Shared visual vocabulary with Pluribus; do not invent observed action/stack."""
    position = canonical_position(s['position'], 6)
    hero=POSITIONS.index(position) if position in POSITIONS else 0
    villain=POSITIONS.index('BTN') if 'BTN' in s['question'] and position!='BTN' else (hero+2)%6
    if villain==hero: villain=(hero+1)%6
    seats=[]
    for i,pos in enumerate(POSITIONS):
        x,y=SEATS[i]
        ishero=i==hero
        isvill=i==villain
        name='YOU' if ishero else profile if isvill else 'Pool seat'
        shown=_cards(s['hand']) if ishero else '<span class="hl-back">♠</span><span class="hl-back">♠</span>'
        css=' hero' if ishero else ' villain' if isvill else ''
        # No false fold markers: scenarios do not specify complete seat-by-seat actions.
        seats.append(f'<div class="hl-seat{css}" style="left:{x}%;top:{y}%"><span class="hl-badge">{pos}</span><strong>{_esc(name)}</strong><div class="hl-sub">'+('HERO' if ishero else 'Modeled opponent' if isvill else 'Status unknown')+'</div><div>'+shown+'</div></div>')
    board=_cards(s['board']) or '<span class="hl-empty">Preflop</span>'
    pot=f'Gross pot ${s["pot"]}' if s.get('pot') is not None else 'Pot not specified in source scenario'
    st.markdown('''<style>
    .hl-felt{position:relative;max-width:850px;width:100%;height:365px;margin:30px auto 22px;border:12px solid #27333a;border-radius:48% / 43%;background:radial-gradient(ellipse,#27815a,#155c40 70%,#0e4737);box-shadow:inset 0 0 0 4px #9cb9a4;color:white;box-sizing:border-box}
    .hl-seat{position:absolute;transform:translate(-50%,-50%);width:116px;text-align:center;background:#182d31f2;border:1px solid #91b1a5;border-radius:10px;padding:7px 4px;font-size:11px;line-height:1.4}
    .hl-seat.hero{border:3px solid #f4cc68}.hl-seat.villain{border:2px solid #8bd5b4}
    .hl-seat strong{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .hl-sub{font-size:9px;color:#c5e3d5;margin:2px 0}
    .hl-badge{position:absolute;right:-12px;top:-20px;width:34px;height:34px;display:flex;align-items:center;justify-content:center;background:#4b587f;color:white;border:2px solid white;border-radius:50%;font-size:11px;font-weight:800}
    .hl-card{display:inline-flex;align-items:center;justify-content:center;width:32px;height:44px;background:white;border-radius:5px;border:1px solid #d5d5d5;font-weight:800;font-size:19px;box-shadow:1px 2px 4px #0004;margin:2px}
    .hl-seat .hl-card{width:25px;height:35px;font-size:15px}
    .hl-back{display:inline-block;background:#f8f8f4;border:2px solid #e8e2d3;border-radius:4px;color:#33658a;font-weight:800;font-size:18px;width:19px;height:28px;line-height:25px;margin:1px}
    .hl-center{position:absolute;left:50%;top:49%;transform:translate(-50%,-50%);width:75%;text-align:center;font-size:13px}.hl-empty{color:#d8eee2}
    @media(max-width:650px){.hl-felt{height:295px;border-width:8px}.hl-seat{width:84px;font-size:9px;padding:5px 2px}.hl-badge{width:29px;height:29px;font-size:9px}.hl-card{width:25px;height:35px;font-size:15px}.hl-seat .hl-card{width:22px;height:31px;font-size:13px}.hl-center{font-size:11px}}
    </style>''',unsafe_allow_html=True)
    st.markdown('<div class="hl-felt">'+''.join(seats)+f'<div class="hl-center">{board}<div style="margin-top:10px">{_esc(s["street"])} · {_esc(pot)}</div></div></div>',unsafe_allow_html=True)


def _next(lesson):
    st.session_state.hl_serial=st.session_state.get('hl_serial',0)+1
    seed=random.SystemRandom().randrange(1,2**31)
    if lesson=='A4s versus a tight 3-bettor':
        s=a4_scenario(seed,'Preflop' if st.session_state.hl_serial%2 else 'Flop')
    else:
        s=scenario(seed,lesson,st.session_state.hl_serial)
    st.session_state.hl_hand=s
    st.session_state.hl_answer=None
    st.session_state.hl_confidence=3


def _history(db):
    try: rows=db.rows('decisions')
    except Exception: return []
    out=[]
    for r in rows:
        try: ctx=json.loads(r.get('context') or '{}')
        except (ValueError,TypeError): continue
        if ctx.get('course')=='helena_cash_lab': out.append((r,ctx))
    return out


def render_helena_cash_lab(db):
    st.header('Helena Cash Lab')
    from helena_player_pool import render_player_pool
    training_tab, player_tab = st.tabs(['Decision Training', 'Real Helena Player Pool'])
    with player_tab:
        render_player_pool(db)
    with training_tab:
        _render_training(db)

def _render_training(db):
    st.caption('Synthetic low-stakes scenarios · Pluribus-style table · assumptions, not measured Montana frequencies or solver EV')
    with st.expander('Training filters and population assumptions',expanded=not st.session_state.get('hl_started',False)):
        lesson=st.selectbox('Situation',list(LESSONS)+['A4s versus a tight 3-bettor'],key='hl_lesson')
        profile=st.selectbox('Opponent archetype',list(PROFILES),index=5,key='hl_profile')
        col1,col2,col3=st.columns(3)
        vpip=col1.slider('Assumed VPIP %',10,80,PROFILES[profile]['vpip'],key=f'hl_vpip_{profile}')
        pfr=col2.slider('Assumed PFR %',0,60,PROFILES[profile]['pfr'],key=f'hl_pfr_{profile}')
        bluff=col3.slider('Assumed bluff %',0,60,PROFILES[profile]['bluff'],key=f'hl_bluff_{profile}')
        st.caption(PROFILES[profile]['description']+' Parameters are provisional and do not yet change curated scenario answers.')
    config=(lesson,profile)
    if st.session_state.get('hl_config')!=config or 'hl_hand' not in st.session_state:
        st.session_state.hl_config=config
        _next(lesson)
    st.session_state.hl_started=True
    s=st.session_state.hl_hand
    st.markdown(f'**{_esc(lesson)}** · {_esc(s["street"])} · {_esc(canonical_position(s["position"], 6))} · 1/2 NL')
    with st.expander('Previous action / decision setup',expanded=True):
        st.write(s['question'])
        st.caption('The original course supplies a situation summary, not a complete hand-history log. Unknown seats, bets and stacks are not reconstructed.')
    _table(s,profile)
    st.caption(f'Illustrative scenario #{st.session_state.hl_serial} · Hero effective stack ${s["stack"]} when specified · $800 gross pot cap')
    if st.session_state.hl_answer is None:
        st.markdown('**Your decision**')
        st.select_slider('Confidence',options=[1,2,3,4,5],key='hl_confidence')
        cols=st.columns(len(s['actions']))
        for i,(col,action) in enumerate(zip(cols,s['actions'])):
            if col.button(action,key=f'hl_guess_{i}',use_container_width=True):
                st.session_state.hl_answer=action
                if 'hl_session' not in st.session_state:
                    st.session_state.hl_session=db.start_session('montana_practice',{'course':'helena_cash_lab'})
                context={'course':'helena_cash_lab','scenario_id':s['id'],'lesson':lesson,'profile':profile,'position':s['position'],'baseline':s['baseline'],'matched_baseline':action==s['baseline'],'confidence':st.session_state.hl_confidence,'assumptions':{'vpip_pct':vpip,'pfr_pct':pfr,'bluff_pct':bluff},'synthetic':True}
                db.decision(st.session_state.hl_session,'montana_practice',s['street'],action,context,feedback=s['reason'])
                st.rerun()
    else:
        choice=st.session_state.hl_answer
        if choice==s['baseline']: st.success(f'Baseline matched: {choice}')
        else: st.warning(f'Your action: {choice} · Illustrative baseline: {s["baseline"]}')
        with st.expander('Review strategic context · Helena exploit coaching',expanded=True):
            st.write(s['reason'])
            st.markdown('**Range and response questions**')
            st.write('What worse hands call a value bet? Which stronger hands fold to a bluff? How often does this opponent bluff the current line? Does the pot cap or rake change the decision?')
            st.caption(f'Profile assumption: VPIP {vpip}%, PFR {pfr}%, bluff {bluff}%. No numerical EV or solver endorsement is inferred from these settings.')
            st.write('A different opponent range or response frequency can make a different action preferable.')
        if st.button('Deal next Helena hand',type='primary',key='hl_next'):
            _next(lesson);st.rerun()
    with st.expander('Helena Coaching Dashboard',expanded=False):
        history=_history(db)
        n=len(history); matched=sum(bool(ctx.get('matched_baseline')) for _,ctx in history)
        a,b,c=st.columns(3)
        a.metric('Decisions',n);b.metric('Baseline matches',matched);c.metric('Agreement',f'{matched/n:.0%}' if n else '—')
        st.caption('Agreement with illustrative coaching defaults is not poker EV. Local SQLite records may disappear on Streamlit restart until Helena cloud persistence is added.')
        if history:
            by={}
            for r,ctx in history:
                key=(ctx.get('profile','Unknown'),r.get('street','?'))
                z=by.setdefault(key,[0,0]);z[0]+=1;z[1]+=int(bool(ctx.get('matched_baseline')))
            st.dataframe([{'Profile':p,'Street':street,'Decisions':v[0],'Baseline agreement':f'{v[1]/v[0]:.0%}'} for (p,street),v in sorted(by.items())],hide_index=True,use_container_width=True)
        if n<20: st.info('At least 20 relevant decisions are needed before suggesting a directional training tendency.')
    with st.expander('Model provenance and limitations'):
        st.write('v1 uses the existing curated Helena Cash Course, randomized suit transformations and six configurable hypothetical opponent archetypes. It is not yet an empirically calibrated synthetic population or a full game-tree simulator. Opponent settings are recorded with each decision but do not modify the baseline answer.')
        st.write('No live population frequencies, opponent hole cards, complete betting history, or EV are fabricated. Future versions can ingest licensed/available hand histories and validate simulated behavior against measured observations.')
