"""Evidence-aware, lightweight decision coaching. No solver or external AI required."""
from __future__ import annotations
from pluribus_action_context import reconstruct, STREETS
from poker_positions import canonical_position


def legal_decision(raw):
    p=raw.split()
    return len(p)>=2 and p[0].startswith('p') and p[0][1:].isdigit() and p[1] in ('f','cc','cbr')


def classify_cards(cards):
    tokens=cards.split()
    if len(tokens)!=2:return 'unavailable'
    a,b=tokens
    if a[0]==b[0]:return 'pocket pair'
    return 'suited' if a[1]==b[1] else 'offsuit'


def hole(hand,seat):
    for a in hand['actions']:
        if a.startswith(f'd dh p{seat+1} '):
            raw=a.split()[-1]
            return ' '.join(raw[i:i+2] for i in range(0,len(raw),2))
    return 'unavailable'


def board(hand,at):
    raw=''.join(a.split()[-1] for a in hand['actions'][:at] if a.startswith('d db '))
    return ' '.join(raw[i:i+2] for i in range(0,len(raw),2)) or 'Preflop'


def coaching(hand,seat,at,bb,guess=None,actual=None,position=None,helena=True):
    """Return grounded hand facts and conditional theory prompts, never fabricated solver output."""
    info=reconstruct(hand,at,bb)
    street=info['street']; to_call=info['to_call_bb']; pot=info['pot_bb']
    cards=hole(hand,seat); board_cards=board(hand,at)
    history=[]
    for s in STREETS[:info['street_index']+1]:
        events=info['records'][s]
        history.append((s,' → '.join(f"{x['player']} {x['label']}" for x in events) or 'No prior actions'))
    notes=[]
    if street=='Preflop':
        notes.append('Start with position, prior raise sizes, stack depth, and the range that reaches this node. A single combination can be mixed between actions.')
        if to_call>0: notes.append(f'Calling requires {to_call:g} BB more into a {pot:g} BB pot; the immediate pot-odds threshold is {100*to_call/(pot+to_call):.1f}% equity before accounting for future betting and equity realization.')
        else: notes.append('Compare opening, limping, and checking incentives; a passive action is not automatically a mistake.')
    else:
        notes.append('Compare range advantage and nut advantage, hand strength, board connectivity, blockers, and position before assigning a betting frequency.')
        if to_call>0: notes.append(f'Facing {to_call:g} BB into {pot:g} BB, the immediate call threshold is {100*to_call/(pot+to_call):.1f}% equity, before future action and equity realization.')
        else: notes.append('With no bet to face, checking can protect a checking range, realize equity, and induce bluffs; betting can extract thin value or deny equity.')
        notes.append('Identify which stronger hands prefer value betting, which draws have fold equity, and which medium-strength hands prefer checking. These are hypotheses until ranges are supplied.')
    if actual=='Bet / raise':notes.append('Observed aggression: investigate whether value, protection, or fold equity could justify the size. This record does not reveal Pluribus’s intended motive.')
    elif actual=='Check / call':notes.append('Observed passive action: consider pot control, range protection, showdown value, and keeping weaker holdings in the opponent range.')
    elif actual=='Fold':notes.append('Observed fold: compare required equity with the continuing range, reverse implied odds, and the cost of future streets.')
    if guess and actual and guess!=actual:notes.append(f'Your prediction was {guess}; the recorded action was {actual}. The disagreement identifies a review spot, not necessarily an incorrect poker decision.')
    helena_notes=[]
    if helena:
        helena_notes=['Model assumption (not measured data): Helena opponents are more value-heavy when betting and calling, and tend to underbluff.',
                      'Against a large bet or raise, tighten bluff-catching unless the opponent has demonstrated enough bluffs; against sticky calling ranges, shift bets toward hands that can be called by worse.',
                      'Do not automatically copy the Pluribus action: six-max historical strategy and an $800-capped Montana live game have different incentives.']
    return {'street':street,'cards':cards,'hand_type':classify_cards(cards),'board':board_cards,'pot_bb':pot,
            'to_call_bb':to_call,'position':canonical_position(position, len(hand['players'])) or 'not verified','history':history,'theory':notes,'helena':helena_notes}


def render_coaching(hand,seat,at,bb,guess=None,actual=None,position=None,key='coach'):
    import streamlit as st
    c=coaching(hand,seat,at,bb,guess,actual,position)
    st.markdown(f"**{c['street']} · {c['position']} · {c['cards']}** ({c['hand_type']})")
    st.caption(f"Board: {c['board']} · Pot: {c['pot_bb']:g} BB · To call: {c['to_call_bb']:g} BB")
    with st.expander('Verified action history',expanded=False):
        for street,line in c['history']:st.markdown(f'**{street}:** {line}')
    st.markdown('**Poker theory — questions and conditional explanations**')
    for note in c['theory']:st.write('• '+note)
    with st.expander('Helena population adjustment (assumption)',expanded=False):
        for note in c['helena']:st.write('• '+note)
    st.caption('This is a hand-history-based teaching aid, not a live solver, Pluribus internal reasoning, action frequency, or EV estimate.')
