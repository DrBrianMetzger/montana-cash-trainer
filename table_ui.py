"""Montana Cash Trainer: self-contained visual decision table.

Compatible with app.py's render_table(db) import. This is a visual
scenario trainer, NOT a replacement for the original multiway engine.
No solver EV, full betting engine, or showdown is claimed.
"""
from __future__ import annotations
import html
import random
import streamlit as st

RANKS = '23456789TJQKA'
SUITS = 'shdc'
CAP = 800.0

SEATS = [
    ('MoleculeMike','UTG',7,17), ('HelenaHomie','UTG+1',29,5),
    ('Montana Regular A','LJ',51,4), ('Montana Regular B','HJ',73,7),
    ('Montana Regular C','CO',91,25), ('You','BTN',78,80),
    ('SantiNobu','SB',29,79), ('PedaltotheMetalLisa','BB',7,57),
]
SCENARIOS = [
    {'title':'Isolation raise versus limpers','hero':'Ah Qh','board':'', 'pot':9,
     'to_call':2,'action':'Preflop','bettor':None,'bet_amount':0,'description':'Three players limp for $2. You are on the button with A♥ Q♥. What is your plan?',
     'feedback':'Consider an isolation raise for value against wide limping ranges. Sizing should reflect callers and your position; the best size depends on their tendencies.'},
    {'title':'Facing a short-stack open','hero':'Ts 9s','board':'','pot':18,
     'to_call':15,'action':'Preflop','bettor':'UTG','bet_amount':15,'description':'An $80 stack opens to $15 from UTG. You hold T♠ 9♠ in the cutoff.',
     'feedback':'The low stack-to-pot ratio reduces implied odds for suited connectors. Folding can be reasonable against a tight early-position range.'},
    {'title':'Top pair versus aggression','hero':'As Kh','board':'Ks 7h 2d','pot':72,
     'to_call':24,'action':'Flop','bettor':'BB','bet_amount':24,'description':'Lisa bets $24 into $48 on K♠ 7♥ 2♦. You hold A♠ K♥.',
     'feedback':'Calling can retain weaker hands and bluffs. Raising may build value, but evaluate the opponent’s continuing range and who else remains in the pot.'},
    {'title':'Multiway overpair','hero':'Qs Qh','board':'5s 6d 7c','pot':68,
     'to_call':0,'action':'Flop','bettor':None,'bet_amount':0,'description':'You 3-bet QQ from the small blind; two players called. The flop is 5♠ 6♦ 7♣.',
     'feedback':'A connected multiway board favors more cautious continuation betting than a dry heads-up flop. Consider range interaction and likely calling hands.'},
]

def _card(token):
    if not token:
        return ''
    rank, suit = token[:-1], token[-1].lower()
    symbol = {'s':'♠','h':'♥','d':'♦','c':'♣'}.get(suit,'?')
    color = '#b91c1c' if suit in 'hd' else '#111827'
    return f'<span class="mt-card" style="color:{color}">{html.escape(rank)}{symbol}</span>'


def _new_scenario():
    st.session_state.mt_visual_index = random.randrange(len(SCENARIOS))
    st.session_state.mt_visual_answer = None
    st.session_state.mt_visual_number = st.session_state.get('mt_visual_number',0)+1


def render_table(db=None):
    """Render a graphical eight-seat scenario and real Streamlit controls."""
    if 'mt_visual_index' not in st.session_state:
        st.session_state.mt_visual_index = 0
        st.session_state.mt_visual_answer = None
        st.session_state.mt_visual_number = 1
    s = SCENARIOS[st.session_state.mt_visual_index]
    top1,top2 = st.columns([3,1])
    top1.subheader('Visual Practice Table')
    if top2.button('Next scenario', key='mt_visual_next', use_container_width=True):
        _new_scenario(); st.rerun()
    show_bet_chips = st.toggle('🪙 Show bet chips', value=True, key='mt_show_bet_chips', help='Display the bettor’s chip stack and amount on the felt.')
    show_positions = st.toggle('🔘 Show position circles', value=True, key='mt_show_position_circles', help='Show large colored position badges at every seat, including the dealer button.')
    st.caption('Visual decision drills · 8 seats · $1/$2 · $800 gross pot cap · not a full-hand betting simulator')
    st.markdown('''<style>
    .mt-felt{position:relative;width:100%;max-width:900px;height:440px;margin:16px auto 22px;
      border:13px solid #252b32;border-radius:48% / 44%;background:radial-gradient(ellipse,#247d55 0%,#155b40 68%,#0c4433 100%);
      box-shadow:inset 0 0 0 4px #a0b8a3,0 9px 25px #0003;color:white;box-sizing:border-box}
    .mt-seat{position:absolute;transform:translate(-50%,-50%);width:115px;text-align:center;
      padding:5px 3px;border-radius:9px;background:#152a2cee;border:1px solid #8da69e;color:#fff;font-size:11px;line-height:1.35}
    .mt-seat.hero{border:2px solid #f8cc6a;background:#182c32}
    .mt-pos-badge{position:absolute;top:-17px;right:-12px;width:36px;height:36px;display:flex;align-items:center;justify-content:center;border-radius:50%;border:2px solid #fff;color:#fff;background:#2555a3;font-size:10px;font-weight:900;box-shadow:0 2px 6px #0009;z-index:3}
    .mt-pos-badge.mt-dealer{background:#f3c85a;color:#17232c;border-color:#fff;font-size:11px}
    .mt-pos-badge.mt-blind{background:#a94d38}
    .mt-pos-badge.mt-early{background:#505b7e}
    .mt-pos-badge.mt-late{background:#167c67}
    .mt-pos-badge.mt-hero{box-shadow:0 0 0 3px #ffdb71,0 2px 7px #0009}
    
    .mt-bet{position:absolute;left:50%;top:50%;z-index:5;display:flex;align-items:center;gap:5px;transform:translate(-50%,-50%);pointer-events:none;white-space:nowrap}
    .mt-chip-stack{position:relative;width:30px;height:30px;flex:none}
    .mt-chip{position:absolute;left:0;width:27px;height:13px;border-radius:50%;border:3px dashed #f6f0d6;background:#b83c39;box-shadow:0 1px 2px #0008;box-sizing:border-box}
    .mt-chip:nth-child(1){top:13px}.mt-chip:nth-child(2){top:8px}.mt-chip:nth-child(3){top:3px}
    .mt-chip-amount{font-size:13px;font-weight:800;color:#fff;background:#152a2cdb;border:1px solid #e9d4a4;border-radius:12px;padding:3px 7px;text-shadow:0 1px 1px #000}
    .mt-seat b{display:block;font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .mt-center{position:absolute;top:45%;left:50%;transform:translate(-50%,-50%);text-align:center;width:72%}
    .mt-cards{display:flex;gap:5px;justify-content:center;margin:10px 0}
    .mt-card{display:inline-flex;justify-content:center;align-items:center;width:34px;height:47px;border-radius:5px;
      background:#fff;border:1px solid #b9b9b9;font-size:19px;font-weight:800;box-shadow:1px 2px 3px #0004}
    .mt-meta{font-size:13px;color:#f1f7f3}.mt-hero-cards{margin-top:5px}.mt-hero-cards .mt-card{width:26px;height:35px;font-size:15px}
    @media(max-width:650px){.mt-felt{height:340px;border-width:8px}.mt-seat{width:80px;font-size:9px}.mt-seat b{font-size:9px}.mt-card{width:27px;height:39px;font-size:16px}}
    </style>''', unsafe_allow_html=True)
    seats=[]
    for name,pos,x,y in SEATS:
        hero = name == 'You'
        badge_class = 'mt-dealer' if pos == 'BTN' else ('mt-blind' if pos in ('SB','BB') else ('mt-early' if pos in ('UTG','UTG+1') else 'mt-late'))
        badge = (f'<span class="mt-pos-badge {badge_class} {"mt-hero" if hero else ""}" aria-label="Position {html.escape(pos)}">{"D" if pos == "BTN" else html.escape(pos)}</span>') if show_positions else ''
        extra = '<div class="mt-hero-cards">'+_card(s['hero'].split()[0])+_card(s['hero'].split()[1])+'</div>' if hero else ''
        seats.append(f'<div class="mt-seat {"hero" if hero else ""}" style="left:{x}%;top:{y}%"><b>{html.escape(name)}</b>{html.escape(pos)} · $400{badge}{extra}</div>')
    # A bet marker is positioned toward the felt center, in front of the
    # actual acting seat. The amount is explicit and is not inferred from pot.
    chips_html = ''
    bettor = s.get('bettor')
    amount = s.get('bet_amount', 0)
    if show_bet_chips and bettor and amount > 0:
        matching = [(x,y) for _,pos,x,y in SEATS if pos == bettor]
        if matching:
            x,y = matching[0]
            # Move ~14% of the table width toward center, 12% vertically.
            chip_x = x + (50-x)*0.28
            chip_y = y + (50-y)*0.30
            chips_html = (
                f'<div class="mt-bet" style="left:{chip_x:.1f}%;top:{chip_y:.1f}%" '
                f'aria-label="{html.escape(bettor)} bets ${amount:g}">'
                '<div class="mt-chip-stack"><span class="mt-chip"></span>'
                '<span class="mt-chip"></span><span class="mt-chip"></span></div>'
                f'<span class="mt-chip-amount">${amount:g}</span></div>'
            )
    board=''.join(_card(t) for t in s['board'].split())
    center=f'<div class="mt-center"><div class="mt-meta">{html.escape(s["action"])} · POT ${s["pot"]:.0f}</div><div class="mt-cards">{board}</div><div class="mt-meta">${CAP-s["pot"]:.0f} remaining to cap</div></div>'
    st.markdown('<div class="mt-felt">'+''.join(seats)+center+chips_html+'</div>',unsafe_allow_html=True)
    st.progress(min(1.0,s['pot']/CAP),text=f'Gross pot ${s["pot"]:.2f} / $800 (rake counts toward cap)')
    st.markdown(f'**{s["title"]}** · Scenario #{st.session_state.mt_visual_number}')
    st.write(s['description'])
    st.caption(f'Amount facing you: ${s["to_call"]:.2f}. These are fixed training scenarios, not live calculated legal actions.')
    options = ['Fold','Call','Raise'] if s['to_call'] else ['Check','Bet']
    if st.session_state.mt_visual_answer is None:
        cols=st.columns(len(options))
        for col,action in zip(cols,options):
            if col.button(action,key=f'mt_visual_{action}',use_container_width=True):
                st.session_state.mt_visual_answer=action
                st.rerun()
    else:
        st.success(f'Your choice: {st.session_state.mt_visual_answer}')
        st.info(s['feedback'])
        st.caption('This feedback is qualitative; no solver-backed grading or EV is implied.')
        if st.button('Try another hand',key='mt_visual_again'):
            _new_scenario();st.rerun()
