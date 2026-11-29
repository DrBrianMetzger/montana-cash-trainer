"""Milestone 3A Streamlit full-hand cash simulation, isolated from existing labs."""
import json
import streamlit as st
from simulation_3a_engine import Game, CAP

DEFAULT_STACKS=[200,50,80,100,120,200,200,400]

def _show_table(g):
    st.markdown('### ♠ Helena Cash Table · $1/$2')
    st.caption(f'Hand {g.hand_no} · {g.street} · Button: {g.players[g.button].name} · Gross pot ${g.pot} / ${CAP}')
    # Reuse the Pluribus green visual styling for six-handed games; 8-handed
    # table uses a seat grid because the shared renderer is six-seat only.
    if len(g.players)==6:
        try:
            from pluribus_table import render_pluribus_table
            # Present full current board/action state with no hidden opponent cards.
            actions=[f'd dh p1 {"".join(g.players[0].hole)}']
            if g.board:actions.append(f'd db {"".join(g.board[:3])}')
            if len(g.board)>3:actions.append(f'd db {g.board[3]}')
            if len(g.board)>4:actions.append(f'd db {g.board[4]}')
            snapshot={'players':[p.name for p in g.players],
                      'starting_stacks':[float(p.stack+p.total) /2 for p in g.players],
                      'blinds_or_straddles':[1.0 if i==g.sb else 2.0 if i==g.bb else 0.0 for i in range(6)],
                      'actions':actions}
            render_pluribus_table(snapshot,0,len(actions),bb=2.0,show_positions=False,show_chips=False)
        except (ImportError,TypeError,ValueError):pass
    cols=st.columns(4)
    for i,p in enumerate(g.players):
        status='FOLDED' if p.folded else ('ALL-IN' if p.stack==0 else 'ACTIVE')
        with cols[i%4]:
            st.markdown(f'**{"🟢 " if i==g.turn and not g.finished else ""}{p.name}**')
            st.caption(f'${p.stack} · {status}'+(' · BTN' if i==g.button else ''))
    st.markdown('**Board:** '+('  '.join(g.board) if g.board else 'Preflop'))
    st.markdown('**Your cards:** '+'  '.join(g.players[0].hole))
    if g.finished:
        for idx,pot in enumerate(g.pots):
            st.write(f'{"Main" if idx==0 else "Side"} pot ${pot["amount"]}: '+', '.join(g.players[i].name for i in pot['winners']))
    with st.expander('Hand action history',expanded=True):
        st.text('\n'.join(g.log[-35:]))

def render_simulation_3a():
    st.header('♠ Simulation Lab · Milestone 3A')
    st.caption('Full-hand Helena cash play · assumed opponent models · session-local statistics')
    st.warning('Research prototype: opponent policies are illustrative; rake is set to $0 until house rules are confirmed. Pot-cap behavior and short-all-in handling require validation against dealer rulings before relying on profit figures.')
    key='mct_sim_3a_game'
    if key not in st.session_state:st.session_state[key]=None
    if st.session_state[key] is None:
        st.write('**Helena mixed-stack preset** · eight seats, $1/$2, $800 gross pot cap.')
        st.caption('Edit buy-ins before starting. Zero removes a seat from play; use at least four positive stacks.')
        stacks=[];cols=st.columns(4)
        for i,amount in enumerate(DEFAULT_STACKS):
            with cols[i%4]:
                stacks.append(st.number_input('YOU' if i==0 else f'Player {i+1}',min_value=0,max_value=5000,value=amount,step=10,key=f'm3a_stack_{i}'))
        if st.button('Start Helena session',type='primary',key='m3a_start'):
            if sum(x>0 for x in stacks)<4:st.error('At least four funded seats are required.')
            else:
                st.session_state[key]=Game(stacks=stacks)
                st.rerun()
        return
    g=st.session_state[key]
    if not g.finished and g.turn!=0:g.auto_to_hero()
    _show_table(g)
    if g.finished:
        st.success('Hand complete. Stack balances and statistics carried forward.')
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
    st.caption('HUD uses completed dealt hands. Session-local only in 3A; 3B will add Supabase persistence and expanded opportunity-based statistics.')
    if records:
        st.download_button('Export hand histories (JSON)',json.dumps(records,indent=2),file_name='mct_3a_hands.json',mime='application/json',key='m3a_export')
    if st.button('End session / change lineup',key='m3a_reset'):
        st.session_state[key]=None;st.rerun()
