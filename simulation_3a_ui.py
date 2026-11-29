"""Milestone 3C.1 Streamlit full-hand cash simulation, isolated from existing labs."""
import json
import streamlit as st
from simulation_3a_engine import Game, CAP
from helena_bots import PROFILES

DEFAULT_STACKS=[200,200,80,100,120,200,150,60]

def _show_table(g):
    st.markdown('### ♠ Helena Cash Table · $1/$2')
    st.caption(f'Hand {g.hand_no} · {g.street} · Button: {g.players[g.button].name} · Gross pot ${g.pot} / ${CAP}')
    from pluribus_table import render_simulation_game_table
    render_simulation_game_table(g)
    if g.finished:
        for idx,pot in enumerate(g.pots):
            st.write(f'{"Main" if idx==0 else "Side"} pot ${pot["amount"]}: '+', '.join(g.players[i].name for i in pot['winners']))
    with st.expander('Hand action history',expanded=True):
        st.text('\n'.join(g.log[-35:]))
    with st.expander('Why the bots acted (provisional model)', expanded=False):
        for event in g.bot_rule_events[-30:]:
            st.write(f"{event['player']} · {event['street']} · {event['action']}" + (f" ${event['target']}" if event.get('target') is not None else '') + f" — {event['reason']} [{event['rule']}]")

def render_simulation_3a():
    st.header('♠ Simulation Lab · Milestone 3C.1')
    st.caption('Full-hand Helena cash play · named assumption-based opponent models · session-local statistics · Helena behavioral bots')
    st.warning('Research prototype: opponent policies are illustrative; rake is set to $0 until house rules are confirmed. Pot-cap behavior and short-all-in handling require validation against dealer rulings before relying on profit figures.')
    key='mct_sim_3a_game'
    if key not in st.session_state:st.session_state[key]=None
    if st.session_state[key] is None:
        st.write('**Helena mixed-stack preset** · eight seats, $1/$2, $800 gross pot cap.')
        st.caption('Edit buy-ins before starting. Zero removes a seat from play; use at least four positive stacks.')
        stacks=[]; chosen=['hero'];cols=st.columns(4)
        defaults=['trevor','iggy','steve','jen17','alex','passive','short']
        choices=list(PROFILES.keys())
        for i,amount in enumerate(DEFAULT_STACKS):
            with cols[i%4]:
                if i:
                    default_key=defaults[i-1] if i-1<len(defaults) else choices[0]
                    selected=st.selectbox(f'Seat {i+1} opponent',choices,index=choices.index(default_key),format_func=lambda k: PROFILES[k].display_name,key=f'm3a_profile_{i}')
                    chosen.append(selected)
                stacks.append(st.number_input('YOU' if i==0 else f'Buy-in: {PROFILES[chosen[i]].display_name}',min_value=0,max_value=5000,value=amount,step=10,key=f'm3a_stack_{i}'))
        if st.button('Start Helena session',type='primary',key='m3a_start'):
            if sum(x>0 for x in stacks)<4:st.error('At least four funded seats are required.')
            elif len(set(chosen[1:])) != len(chosen[1:]): st.error('Select a different opponent for each seat.')
            else:
                st.session_state[key]=Game(stacks=stacks,profiles=chosen)
                st.rerun()
        return
    g=st.session_state[key]
    if not g.finished and g.turn!=0:g.auto_to_hero()
    _show_table(g)
    if g.finished:
        st.success('Hand complete. Stack balances and statistics carried forward.')
        if len(g.players)>1 and g.players[1].profile=='trevor':
            summary=g.trevor_session_summary()
            st.caption(f'Trevor session: ${summary["current_profit"]:+} profit · peak ${summary["peak_profit"]:+} · drawdown ${summary["drawdown"]} · rebuys {summary["rebuys"]}/1')
            if summary['drawdown']>=150 and summary['peak_profit']>0:
                st.info('Trevor may cash out after giving back a substantial portion of his peak profit. This is an observed tendency, not a measured departure probability.')
            if g.players[1].stack==0 and summary['rebuys']<1:
                if st.button('Trevor rebuys $200 (optional)',key=f'trevor_rebuy_{g.hand_no}'):
                    g.trevor_rebuy();st.rerun()
        if st.button('Deal next hand',type='primary',key='m3a_next'):
            g.new_hand();g.auto_to_hero();st.rerun()
    elif g.turn==0:
        due=g.effective_call(0)
        maximum=g.max_target(0)
        st.info(f'Dealer: ${due} to call · Maximum raise-to ${maximum} · ${g.remaining()} gross cap capacity remains')
        legal=g.legal(0)
        choice=st.radio('Your action',legal,horizontal=True,key=f'm3a_choice_{g.hand_no}_{g.street}_{len(g.log)}')
        target=None
        if choice in ('Raise','Bet'):
            min_target=min(max(g.current_bet+g.last_full_raise,g.players[0].street_paid+1),maximum)
            target=st.number_input('Raise to ($)',min_value=int(min_target),max_value=int(maximum),value=int(min_target),step=1,key=f'm3a_raise_{g.hand_no}_{g.street}_{len(g.log)}')
        if st.button('Act',type='primary',key=f'm3a_act_{g.hand_no}_{g.street}_{len(g.log)}'):
            try:
                g.act(0,choice,target);g.auto_to_hero();st.rerun()
            except ValueError as exc:st.error(str(exc))
    records=g.completed
    st.divider();st.subheader('My session statistics')
    n=sum(r['hero_dealt'] for r in records)
    a,b,c,d=st.columns(4)
    a.metric('Completed hands',len(records))
    b.metric('VPIP',f'{sum(r["hero_vpip"] for r in records)/n:.1%}' if n else '—')
    c.metric('PFR',f'{sum(r["hero_pfr"] for r in records)/n:.1%}' if n else '—')
    d.metric('Net $ (unraked)',f'${sum(r["hero_won"]-r["hero_contributed"] for r in records):+}')
    st.caption('HUD uses completed dealt hands. Session-local only in 3A; future release may add Supabase persistence and expanded opportunity-based statistics.')
    if records:
        st.download_button('Export hand histories (JSON)',json.dumps(records,indent=2),file_name='mct_3a_hands.json',mime='application/json',key='m3a_export')
    if st.button('End session / change lineup',key='m3a_reset'):
        st.session_state[key]=None;st.rerun()
