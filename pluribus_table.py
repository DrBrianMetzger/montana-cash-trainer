"""Visual, information-safe six-seat PHH decision snapshot for MCT."""
from __future__ import annotations
import html
import re
import streamlit as st
from pluribus_action_context import reconstruct
from poker_positions import SIX_MAX_POSTFLOP, canonical_position

# Clockwise seats around oval; positions are derived from conventional blind assignments.
COORDS = [(50, 9), (80, 23), (80, 77), (50, 91), (20, 77), (20, 23)]
SUITS = {'s': '♠', 'h': '♥', 'd': '♦', 'c': '♣'}

def card_html(token: str) -> str:
    if not re.fullmatch(r'(?:[2-9TJQKA])[shdc]', token):
        return ''
    rank, suit = token[0], token[1]
    color = '#b42335' if suit in 'hd' else '#17222b'
    return f'<span class="pb-card" style="color:{color}">{rank}{SUITS[suit]}</span>'

def split_cards(raw: str) -> list[str]:
    return re.findall(r'[2-9TJQKA][shdc]', raw)

def state_at(hand: dict, decision_idx: int) -> dict:
    """Only information prior to the decision; no future actions or private cards."""
    players = hand['players']
    n = len(players)
    stacks = [float(v) for v in hand.get('starting_stacks', [0]*n)]
    contributions = [0.0]*n
    street_contributions = [0.0]*n
    folded = set()
    board = []
    latest_bettor = None
    latest_amount = 0.0
    blinds = hand.get('blinds_or_straddles', [0]*n)
    for seat, amount in enumerate(blinds[:n]):
        amt = max(0.0, float(amount))
        contributions[seat] += amt
        street_contributions[seat] += amt
    for action in hand['actions'][:decision_idx]:
        parts = action.split()
        if len(parts) >= 3 and parts[:2] == ['d', 'db']:
            board.extend(split_cards(parts[2]))
            street_contributions = [0.0]*n
            latest_bettor = None
            latest_amount = 0.0
        elif len(parts) >= 2 and re.fullmatch(r'p\d+', parts[0]):
            seat = int(parts[0][1:])-1
            if not 0 <= seat < n:
                continue
            kind = parts[1]
            if kind == 'f':
                folded.add(seat)
            elif kind == 'cbr' and len(parts) >= 3:
                # PHH cbr amount is a total contribution for this street.
                # Only use values if valid; otherwise no graphic is shown.
                try:
                    target = float(parts[2])
                except ValueError:
                    continue
                delta = max(0.0, target-street_contributions[seat])
                contributions[seat] += delta
                street_contributions[seat] += delta
                latest_bettor = seat
                latest_amount = delta
            elif kind == 'cc':
                target = max(street_contributions)
                delta = max(0.0, target-street_contributions[seat])
                contributions[seat] += delta
                street_contributions[seat] += delta
    antes = hand.get('antes', [0]*n)
    ante_total = sum(float(a) for a in antes[:n])
    pot = sum(contributions) + ante_total
    return {'board': board, 'stacks': [max(0.0, stacks[i]-contributions[i]-float(antes[i] if i < len(antes) else 0)) for i in range(n)],
            'pot': pot, 'folded': folded, 'latest_bettor': latest_bettor,
            'latest_amount': latest_amount, 'contributions': contributions}


def infer_positions(hand: dict) -> list[str] | None:
    """Derive conventional 6-max positions only when blinds and action order agree."""
    players = hand.get('players', [])
    blinds = hand.get('blinds_or_straddles', [])
    if len(players) != 6 or len(blinds) != 6:
        return None
    try:
        positive = [(i, float(x)) for i, x in enumerate(blinds) if float(x) > 0]
    except (TypeError, ValueError):
        return None
    if len(positive) != 2:
        return None
    # The SB can be at seat 6 and the BB at seat 1; never assume
    # that the smaller blind appears first in the seating array.
    sb, sb_amount = min(positive, key=lambda item: item[1])
    bb, bb_amount = max(positive, key=lambda item: item[1])
    if bb != (sb + 1) % 6 or not 0 < sb_amount < bb_amount:
        return None
    # First preflop voluntary action should be UTG, immediately left of BB.
    first = next((a for a in hand.get('actions', []) if re.match(r'^p\d+ (?:f|cc|cbr)(?: |$)', a)), None)
    if first is None or int(first.split()[0][1:]) - 1 != (bb + 1) % 6:
        return None
    labels = [''] * 6
    for offset, label in enumerate(SIX_MAX_POSTFLOP):
        labels[(sb + offset) % 6] = label
    return labels

POSITION_COLORS = {'SB':'#a84a3b', 'BB':'#a84a3b', 'LJ':'#555f8b', 'UTG':'#555f8b',
                   'HJ':'#17836f', 'CO':'#17836f', 'BTN':'#edc457'}

def last_aggression(hand: dict, decision_idx: int, bb: float) -> dict | None:
    """Latest raise/bet this street; label a 3-bet only for the second preflop raise."""
    street = 0
    aggression_count = 0
    last = None
    for action in hand.get('actions', [])[:decision_idx]:
        parts = action.split()
        if parts[:2] == ['d', 'db']:
            street += 1
            aggression_count = 0
            last = None
        elif len(parts) >= 3 and re.fullmatch(r'p\d+', parts[0]) and parts[1] == 'cbr':
            try:
                target = float(parts[2]) / bb
            except (ValueError, ZeroDivisionError):
                continue
            aggression_count += 1
            kind = 'Bet' if street else ('Open' if aggression_count == 1 else f'{aggression_count+1}-bet')
            if street and aggression_count > 1:
                kind = 'Raise'
            last = {'seat': int(parts[0][1:])-1, 'target_bb': target, 'label': f'{kind} to {target:g} BB'}
    return last

def _render_table_style():
    st.markdown('''<style>
    .pb-felt{position:relative;width:100%;max-width:850px;height:355px;margin:26px auto 22px;border:12px solid #27333a;border-radius:48% / 43%;background:radial-gradient(ellipse,#27815a,#155c40 70%,#0e4737);box-shadow:inset 0 0 0 4px #9cb9a4;color:white;box-sizing:border-box}
    .pb-seat{position:absolute;transform:translate(-50%,-50%);width:116px;text-align:center;background:#182d31f2;border:1px solid #91b1a5;border-radius:10px;padding:7px 4px;font-size:11px;line-height:1.5}
    .pb-seat.hero{border:3px solid #f4cc68}.pb-seat.folded{opacity:.56}
    .pb-name{display:block;font-weight:750;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .pb-hero-position{font-size:12px;font-weight:900;color:#ffe18b;letter-spacing:.4px;margin:2px 0}
    .pb-badge{position:absolute;right:-15px;top:-21px;display:flex;align-items:center;justify-content:center;width:39px;height:39px;border-radius:50%;border:3px solid #fff;background:#4b587f;color:#fff;font-size:12px;font-weight:800;box-shadow:0 2px 6px #0007}
    .pb-seat.hero .pb-badge{outline:3px solid #f4cc68;outline-offset:2px}
    .pb-card{display:inline-flex;align-items:center;justify-content:center;width:32px;height:44px;background:white;border-radius:5px;border:1px solid #d5d5d5;font-weight:800;font-size:19px;box-shadow:1px 2px 4px #0004;margin:2px}
    .pb-seat .pb-card{width:25px;height:35px;font-size:15px}
    .pb-center{position:absolute;left:50%;top:49%;transform:translate(-50%,-50%);text-align:center;width:74%;font-size:15px}
    .pb-rail{margin:-13px auto 10px;max-width:850px;text-align:center;color:#dcece4;font-size:12px;line-height:1.45;padding:5px 9px;background:#172923;border:1px solid #47685c;border-radius:9px}\n    .pb-rail b{color:#f5d67a}.pb-rail-sep{color:#8ab9a5;padding:0 4px}\n    .pb-action-strip{position:absolute;left:50%;top:61%;transform:translateX(-50%);max-width:80%;width:max-content;text-align:center;background:#102f29d9;border:1px solid #a4c5b3;border-radius:12px;padding:5px 10px;color:#fff;font-size:12px;line-height:1.35;z-index:2}
    .pb-action-strip small{display:block;color:#c0dfcd;font-size:10px}
    .pb-back{display:inline-block;background:#f8f8f4;border:2px solid #e8e2d3;border-radius:4px;color:#33658a;font-weight:800;letter-spacing:-2px;font-size:18px;width:19px;height:28px;line-height:25px;margin:1px}
    .pb-chip{position:absolute;transform:translate(-50%,-50%);display:flex;align-items:center;gap:5px;z-index:3;white-space:nowrap}
    .pb-stack{position:relative;width:28px;height:28px}.pb-stack i{position:absolute;left:0;width:27px;height:12px;background:#b5413b;border:3px dashed #f9eee1;border-radius:50%;box-sizing:border-box}.pb-stack i:nth-child(1){top:13px}.pb-stack i:nth-child(2){top:8px}.pb-stack i:nth-child(3){top:3px}
    .pb-amount{font-weight:800;font-size:11px;background:#14282c;border:1px solid #ead3a4;border-radius:14px;padding:4px 7px;max-width:112px;white-space:normal;line-height:1.2;text-align:center}
    @media(max-width:650px){.pb-action-strip{top:61%;font-size:10px;padding:4px 7px;max-width:75%}.pb-felt{height:290px;border-width:8px}.pb-seat{width:83px;font-size:9px}.pb-badge{width:34px;height:34px;font-size:10px}.pb-amount{font-size:10px;max-width:85px}.pb-chip{gap:3px}.pb-card{width:25px;height:35px;font-size:15px}.pb-center{font-size:12px}}
    </style>''', unsafe_allow_html=True)

def render_pluribus_table(hand: dict, hero: int, decision_idx: int, bb: float, show_positions=True, show_chips=True, positions_override=None) -> None:
    state = state_at(hand, decision_idx)
    players = hand['players']
    count = min(len(players), 6)
    if count != len(players):
        st.info('Visual table currently supports up to six seats.')
        return
    # PHH seating order is preserved; without button metadata, don't fabricate position badges.
    hero_cards = []
    for action in hand['actions']:
        if action.startswith(f'd dh p{hero+1} '):
            hero_cards = split_cards(action.split()[-1])
            break
    _render_table_style()
    positions = (positions_override if positions_override is not None else infer_positions(hand)) if show_positions else None
    seats = []
    for i, name in enumerate(players):
        x,y=COORDS[i]
        label = canonical_position(positions[i], count) if positions else str(i+1)
        color = POSITION_COLORS.get(label, '#4b587f')
        text_color = '#17222b' if label == 'BTN' else '#ffffff'
        badge = f'<span class="pb-badge" style="background:{color};color:{text_color}">{label}</span>' if show_positions else '' 
        hole = ''.join(card_html(c) for c in hero_cards) if i==hero else ('<span style="font-size:10px;opacity:.8">FOLDED</span>' if i in state['folded'] else '<span class="pb-back">♠</span><span class="pb-back">♠</span>')
        cls = 'hero' if i==hero else ('folded' if i in state['folded'] else '')
        hero_position = f'<div class="pb-hero-position">YOU · {html.escape(label)}</div>' if i == hero and positions else ''
        seats.append(f'<div class="pb-seat {cls}" style="left:{x}%;top:{y}%"><span class="pb-name">{html.escape(str(name))}</span>{hero_position}{state["stacks"][i]/bb:.1f} BB{badge}<div>{hole}</div></div>')
    board=''.join(card_html(c) for c in state['board']) or '<div>Preflop</div>'
    center=f'<div class="pb-center"><div>{board}</div><div style="margin-top:8px">Pot: {state["pot"]/bb:.1f} BB</div></div>'
    chips=[]
    context=reconstruct(hand,decision_idx,bb)
    if show_chips:
        for i,bet in context['live_bets'].items():
            if i>=count or i in context['folded']: continue
            x,y=COORDS[i]
            cx=x+(50-x)*.37
            cy=y+(50-y)*.37
            chips.append(f'<div class="pb-chip" style="left:{cx}%;top:{cy}%">'
                         f'<span class="pb-stack"><i></i><i></i><i></i></span>'
                         f'<span class="pb-amount">{html.escape(bet["label"])}</span></div>')
    chip=''.join(chips)
    current=context['records'][context['street']]
    last_actions=[f'<b>{html.escape(str(x["player"]))}</b> {html.escape(x["label"])}' for x in current if x['label']!='folds']
    rail='<div class="pb-rail">'+(' <span class="pb-rail-sep">→</span> '.join(last_actions[-3:]) if last_actions else f'No action yet on {context["street"].lower()}')+'</div>'
    st.markdown('<div class="pb-felt">'+''.join(seats)+center+chip+'</div>'+rail,unsafe_allow_html=True)


# Full-hand Simulation Lab adapter. Uses the same pb-* CSS and card graphics
# as the original Pluribus table without reconstructing historical PHH actions.
COORDS_EIGHT = [(50, 91), (24, 83), (12, 58), (24, 17),
                (50, 9), (76, 17), (88, 58), (76, 83)]

def render_simulation_game_table(game):
    """Draw the current live Game state; opponent hole cards remain hidden."""
    _render_table_style()
    n = len(game.players)
    coords = COORDS_EIGHT if n == 8 else [
        (50 + 39 * __import__('math').sin(2 * __import__('math').pi * i / n),
         50 + 42 * __import__('math').cos(2 * __import__('math').pi * i / n))
        for i in range(n)
    ]
    active = [i for i, p in enumerate(game.players) if p.dealt]
    labels = [''] * n
    if active:
        # Positions relative to button; preserve the game's actual SB/BB seats.
        labels[game.button] = 'BTN'
        labels[game.sb] = 'SB'
        labels[game.bb] = 'BB'
        remaining = [i for i in active if i not in (game.button, game.sb, game.bb)]
        remaining.sort(key=lambda i: (i - game.bb) % n)
        names = ['UTG', 'UTG+1', 'LJ', 'HJ', 'CO']
        for i, name in zip(remaining, names[-len(remaining):] if len(remaining) <= 5 else names):
            labels[i] = canonical_position(name, len(active))
    seats = []
    chips = []
    for i, p in enumerate(game.players):
        x, y = coords[i]
        label = labels[i] or 'OUT'
        color = POSITION_COLORS.get(label, '#555f8b')
        badge = f'<span class="pb-badge" style="background:{color}">{html.escape(label)}</span>'
        if i == 0:
            hole = ''.join(card_html(c) for c in p.hole)
        elif p.folded or not p.dealt:
            hole = '<span style="font-size:10px;opacity:.8">FOLDED</span>'
        elif game.finished and getattr(game, 'street', '') == 'Showdown':
            hole = ''.join(card_html(c) for c in p.hole)
        else:
            hole = '<span class="pb-back">♠</span><span class="pb-back">♠</span>'
        cls = 'hero' if i == 0 else ('folded' if p.folded else '')
        turn = ' ◉' if not game.finished and game.turn == i else ''
        status = ' · ALL-IN' if p.dealt and p.stack == 0 else ''
        seats.append(f'<div class="pb-seat {cls}" style="left:{x}%;top:{y}%">'
                     f'<span class="pb-name">{html.escape(p.name)}{turn}</span>'
                     f'<div>${p.stack}{status}</div>{badge}<div>{hole}</div></div>')
        if p.street_paid and not p.folded:
            cx = x + (50 - x) * .39
            cy = y + (50 - y) * .39
            chips.append(f'<div class="pb-chip" style="left:{cx}%;top:{cy}%">'
                         f'<span class="pb-stack"><i></i><i></i><i></i></span>'
                         f'<span class="pb-amount">${p.street_paid}</span></div>')
    board = ''.join(card_html(c) for c in game.board) or '<div>Preflop</div>'
    center = (f'<div class="pb-center"><div>{board}</div>'
              f'<div style="margin-top:8px">Gross pot: ${game.pot} / $800</div></div>')
    last = ' → '.join(html.escape(line) for line in game.log[-3:])
    rail = f'<div class="pb-rail">{last or "Waiting for action"}</div>'
    st.markdown('<div class="pb-felt">' + ''.join(seats) + center +
                ''.join(chips) + '</div>' + rail, unsafe_allow_html=True)
