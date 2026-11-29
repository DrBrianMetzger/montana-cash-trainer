"""High Stakes room UI. Reads only pre-decision snapshots from high_stakes.trainer.

This module deliberately never accesses reveal() before the user's prediction.
It does not share widget/session keys with Pluribus.
"""
from __future__ import annotations

import html
import math
import re
from pathlib import Path

import streamlit as st

from pluribus_table import card_html, POSITION_COLORS

_ACTIONS = ('Fold', 'Check', 'Call', 'Bet', 'Raise')
_STREETS = ('preflop', 'flop', 'turn', 'river')


def _fmt(value):
    try:
        v = float(value)
        return f'{v:.3f}'.rstrip('0').rstrip('.') if math.isfinite(v) else '?'
    except (ValueError, TypeError):
        return '?'


def _safe(value):
    return html.escape(str(value), quote=True)


def format_action(action):
    """Preserve anonymous folds, and don't conflate call amount with raise-to."""
    if not action.get('player'):
        n = action.get('count', 1)
        return f'{n} anonymous player(s) fold' if action.get('action', 'fold') == 'fold' else f'{n} anonymous action(s)'
    verb = {'fold': 'folds', 'check': 'checks', 'call': 'calls', 'bet': 'bets', 'raise': 'raises to'}.get(action.get('action'), action.get('action', 'acts'))
    text = f"{action['player']} {verb}"
    if action.get('amount_bb') is not None:
        text += f" {_fmt(action['amount_bb'])} BB"
    return text + (' (all-in)' if action.get('all_in') else '')


def _layout(n):
    """Seat centers distributed around an oval; 2-10 seats without overflow."""
    return [(50 + 38 * math.sin(2 * math.pi * i / n),
             50 - 42 * math.cos(2 * math.pi * i / n)) for i in range(n)]


def _seat_status(seats, history):
    """Only named folds are attributable to seats. Anonymous folds stay anonymous."""
    folded = set()
    for entry in history:
        for action in entry.get('actions', []):
            if action.get('action') == 'fold' and action.get('player'):
                folded.add(action['player'])
    return folded


def _cards(tokens):
    result = ''.join(card_html(str(c)) for c in (tokens or []))
    return result or '<span class="pb-back">♠</span><span class="pb-back">♠</span>'


def _board_through(spot):
    """Spot board is a pre-decision snapshot; never look up the full hand runout."""
    street = str(spot.get('street') or ((spot.get('history') or [{}])[-1].get('street', ''))).lower()
    allowed = {'preflop': 0, 'flop': 3, 'turn': 4, 'river': 5}.get(street, 0)
    return list(spot.get('board') or [])[:allowed]


def render_table(spot, selected_player):
    """Render a pre-decision snapshot, using Pluribus card and badge styling."""
    seats = list(spot.get('seats') or [])
    history = list(spot.get('history') or [])
    n = len(seats)
    if not n:
        st.warning('This decision has no seat data.')
        return
    if n > 10:
        st.warning('This hand has more than ten seats; showing the hand history instead.')
        return
    folded = _seat_status(seats, history)
    coords = _layout(n)
    st.markdown('''<style>
    .hs-felt{position:relative;box-sizing:border-box;width:100%;max-width:850px;height:410px;margin:30px auto 20px;border:11px solid #27333a;border-radius:48% / 43%;background:radial-gradient(ellipse,#27815a,#155c40 70%,#0e4737);box-shadow:inset 0 0 0 4px #9cb9a4;color:white}
    .hs-seat{position:absolute;transform:translate(-50%,-50%);box-sizing:border-box;width:120px;text-align:center;background:#182d31f2;border:1px solid #91b1a5;border-radius:10px;padding:7px 4px;font-size:11px;line-height:1.5}
    .hs-seat.hero{border:3px solid #f4cc68;z-index:2}.hs-seat.folded{opacity:.55}
    .hs-name{font-weight:750;display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .hs-badge{position:absolute;right:-14px;top:-20px;display:flex;align-items:center;justify-content:center;width:36px;height:36px;border-radius:50%;border:3px solid #fff;font-size:11px;font-weight:800;box-shadow:0 2px 6px #0007}
    .hs-seat.hero .hs-badge{outline:3px solid #f4cc68;outline-offset:2px}
    .hs-seat .pb-card{width:25px;height:35px;font-size:15px}
    .hs-center{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);text-align:center;width:55%;font-size:13px}
    .hs-center .pb-card{width:29px;height:39px;font-size:17px}
    .hs-felt .pb-back{display:inline-block;background:#f8f8f4;border:2px solid #e8e2d3;border-radius:4px;color:#33658a;font-weight:800;letter-spacing:-2px;font-size:18px;width:19px;height:28px;line-height:25px;margin:1px}
    .hs-felt .pb-card{display:inline-flex;align-items:center;justify-content:center;background:white;border-radius:5px;border:1px solid #d5d5d5;font-weight:800;box-shadow:1px 2px 4px #0004;margin:2px}
    .hs-history{background:#102f29;border:1px solid #456e60;border-radius:12px;padding:12px;margin:8px 0 16px;font-size:13px}
    .hs-history-line{display:grid;grid-template-columns:65px 1fr;gap:9px;padding:5px 0;border-bottom:1px solid #456e6077}
    .hs-history-line:last-child{border-bottom:0}.hs-street{color:#f4cc68;font-weight:750}
    @media(max-width:650px){.hs-felt{height:330px;border-width:7px;margin:26px auto 18px}.hs-seat{width:87px;font-size:9px;padding:4px 2px}.hs-badge{width:30px;height:30px;font-size:9px;right:-10px;top:-17px}.hs-seat .pb-card{width:21px;height:30px;font-size:13px}.hs-center{font-size:11px;width:51%}.hs-center .pb-card{width:24px;height:34px;font-size:14px}.hs-history{font-size:11px;padding:9px}.hs-history-line{grid-template-columns:52px 1fr;gap:6px}}
    @media(max-width:390px){.hs-felt{height:300px}.hs-seat{width:76px;font-size:8px}.hs-badge{width:26px;height:26px}.hs-seat .pb-card{width:18px;height:27px;font-size:12px}.hs-center .pb-card{width:21px;height:30px;font-size:12px}}
    </style>''', unsafe_allow_html=True)
    # The hero is always visually prominent. Seat ordering and screen names remain unchanged.
    seat_html = []
    for seat, (x, y) in zip(seats, coords):
        name = str(seat.get('player', 'Unknown'))
        position = str(seat.get('position') or '?').upper()
        position = 'BTN' if position in ('BU', 'BUTTON') else position
        is_hero = name == selected_player
        color = POSITION_COLORS.get(position, '#4b587f')
        text_color = '#17222b' if position == 'BTN' else 'white'
        badge = f'<span class="hs-badge" style="background:{color};color:{text_color}">{_safe(position)}</span>'
        hole = _cards(spot.get('hole_cards')) if is_hero and spot.get('hole_cards') else _cards(None)
        cls = 'hero' if is_hero else ('folded' if name in folded else '')
        status = '<div>FOLDED</div>' if name in folded and not is_hero else hole
        # Data supplies starting stacks, not live stacks. Never subtract inferred bets.
        seat_html.append(f'<div class="hs-seat {cls}" style="left:{x:.2f}%;top:{y:.2f}%"><span class="hs-name">{_safe(name)}</span>'
                         f'{badge}<div>{_fmt(seat.get("stack_bb"))} BB start</div><div>{status}</div></div>')
    board = _board_through(spot)
    board_html = ''.join(card_html(c) for c in board) if board else 'Preflop'
    current = history[-1] if history else {}
    pot = current.get('starting_pot_bb')
    pot_label = f'Street-start pot: {_fmt(pot)} BB' if pot is not None else 'Street-start pot: unknown'
    st.markdown('<div class="hs-felt">'+''.join(seat_html)+f'<div class="hs-center">{board_html}<div style="margin-top:9px">{_safe(pot_label)}</div></div></div>', unsafe_allow_html=True)
    lines=[]
    for entry in history:
        street = str(entry.get('street', '?')).title()
        actions = ' → '.join(format_action(a) for a in entry.get('actions', [])) or 'No prior action'
        lines.append(f'<div class="hs-history-line"><span class="hs-street">{_safe(street)}</span><span>{_safe(actions)}</span></div>')
    st.markdown('<div class="hs-history">'+''.join(lines)+'</div>', unsafe_allow_html=True)
    st.caption('Stacks are starting stacks; pot is at the start of the current street. Anonymous folds are not assigned to seats.')


def render_high_stakes_room(load_seed, db=None):
    from helena_player_pool import PoolStore
    from high_stakes_log import render_log, render_saved

    st.header('High Stakes Decision Lab')
    if st.session_state.pop('hs_log_saved', False):
        for key in ('hs_log_id', 'hs_log_note', 'hs_log_source', 'hs_log_timestamp', 'hs_log_cards'):
            st.session_state.pop(key, None)
        st.success('Observation saved.')

    mode = st.radio('High Stakes tools', ('Decision training', 'Log hand / observation', 'Saved observations'),
                    horizontal=True, label_visibility='collapsed', key='hs_v_mode')
    store = PoolStore(getattr(db, 'cloud', None))
    if mode == 'Decision training':
        render_decision_training(load_seed, store if store.cloud else None)
        return

    if not store.cloud:
        st.info('Connect Supabase to log and review observations.')
        return
    if mode == 'Saved observations':
        render_saved(store)
        return
    try:
        hands = load_seed(Path(__file__).resolve().parent / 'high_stakes' / 'seed' / 'hands.jsonl')
    except (OSError, ValueError, KeyError):
        hands = {}
    render_log(store, {player for hand in hands.values() for player in hand.get('drill_players', [])})


def render_decision_training(load_seed, store=None):
    from high_stakes.trainer import decisions, reveal

    seed = Path(__file__).resolve().parent / 'high_stakes' / 'seed' / 'hands.jsonl'
    try:
        hands = load_seed(seed)
    except (OSError, ValueError, KeyError) as exc:
        st.error(f'Could not load High Stakes hand histories: {exc}')
        return
    if store is not None:
        try:
            promoted = store.request('mct_high_stakes_promoted_hands',
                                     params={'select': 'hand', 'limit': 1000})
            for item in promoted:
                hand = item.get('hand')
                if isinstance(hand, dict) and hand.get('id') and hand.get('streets'):
                    hands[hand['id']] = hand
        except RuntimeError as exc:
            st.warning(f'Could not load promoted hands: {exc}')
    players = sorted({p for h in hands.values() for p in h.get('drill_players', [])})
    if not players:
        st.info('No High Stakes hands available.')
        return
    # Compact filters: one expandable panel on mobile, no four-column overflow.
    with st.expander('Filters · player, street, depth, table size', expanded=True):
        player = st.selectbox('Player', players, index=players.index('PR0DIGY') if 'PR0DIGY' in players else 0, key='hs_v_player')
        a,b = st.columns(2)
        street = a.selectbox('Street', ['Any', 'Preflop', 'Flop', 'Turn', 'River'], key='hs_v_street')
        depth = b.selectbox('Minimum effective stack', [0, 150, 200], format_func=lambda x: f'{x}+ BB' if x else 'Any', key='hs_v_depth')
        a,b = st.columns(2)
        sizes = sorted({len(h['seats']) for h in hands.values()})
        size = a.selectbox('Table size', [None, *sizes], format_func=lambda x: str(x) if x else 'Any', key='hs_v_size')
        require_cards = b.checkbox('Known hero cards', value=True, key='hs_v_known')
    filters = (player, street, depth, size, require_cards)
    spots = list(decisions(hands, player, depth, None if street == 'Any' else street.lower(), size, require_cards))
    st.caption(f'{len(spots)} matching decision spots · {len(hands)} hands (seed + promoted)')
    if not spots:
        st.info('No decisions match these filters.')
        return
    state = st.session_state.get('hs_v_drill')
    if state is None or state.get('filters') != filters:
        state = {'filters': filters, 'index': 0, 'guess': None}
        st.session_state['hs_v_drill'] = state
    if state['index'] >= len(spots):
        state.update(index=0, guess=None)
    spot = spots[state['index']]
    st.caption(f"Decision {state['index'] + 1} of {len(spots)} · {str(spot.get('street', '')).title()} · {player}")
    render_table(spot, player)
    if spot.get('effective_bb') is not None:
        st.caption(f"Recorded effective stack: {_fmt(spot['effective_bb'])} BB")
    if state['guess'] is None:
        with st.form('hs_v_prediction_form', clear_on_submit=False):
            guess = st.radio(f'What will {player} do?', _ACTIONS, index=None, horizontal=True, key=f'hs_v_choice_{state["index"]}_{str(filters)}')
            confidence = st.slider('Confidence', 1, 5, 3, key=f'hs_v_confidence_{state["index"]}_{str(filters)}')
            submitted = st.form_submit_button('Lock prediction & reveal', type='primary')
        if submitted:
            if guess is None:
                st.warning('Select an action before revealing.')
            else:
                state['guess'] = guess.lower()
                state['confidence'] = confidence
                st.rerun()
    else:
        # Only now is it legal to retrieve the action and source URLs.
        answer = reveal(hands, spot['decision_id'])
        action = answer['action']
        actual = action.get('action')
        matched = state['guess'] == actual
        color = '#123f2d' if matched else '#4c2327'
        title = '✓ MATCHED' if matched else '✕ DIFFERENT ACTION'
        st.markdown(f'<div style="background:{color};border-left:6px solid {"#2bd484" if matched else "#ff6875"};padding:16px;border-radius:12px;color:white"><b>{title}</b><div>You: {_safe(state["guess"].title())} · Recorded: {_safe(format_action(action))}</div><small>Confidence: {state.get("confidence", 3)}/5</small></div>', unsafe_allow_html=True)
        st.caption('Agreement with a recorded action, not solver optimality or EV.')
        for url in answer.get('source_urls', []):
            if isinstance(url, str) and url.startswith(('https://', 'http://')):
                st.markdown(f'[Source hand history]({url})')
    a,b = st.columns(2)
    if a.button('Previous hand', disabled=state['index'] == 0, key='hs_v_previous'):
        state.update(index=state['index'] - 1, guess=None)
        st.rerun()
    if b.button('Next hand', disabled=state['index'] >= len(spots)-1, key='hs_v_next', type='primary'):
        state.update(index=state['index'] + 1, guess=None)
        st.rerun()
    with st.expander('Technical hand history'):
        for entry in spot.get('history', []):
            st.markdown(f"**{str(entry.get('street', '?')).title()}**")
            st.text('\n'.join(format_action(a) for a in entry.get('actions', [])) or 'No action yet')