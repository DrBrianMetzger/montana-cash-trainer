"""Information-safe PHH action reconstruction for Montana Cash Game Trainer.
All values are derived exclusively from actions before the decision index.
PHH cbr values are total committed on the current street, in chip units.
"""
from __future__ import annotations
import re

from poker_positions import SIX_MAX_POSTFLOP, canonical_position

STREETS = ('Preflop', 'Flop', 'Turn', 'River')

def fmt(value):
    return f'{value:.2f}'.rstrip('0').rstrip('.') if isinstance(value, float) else str(value)

def reconstruct(hand, decision_idx, bb):
    players = hand['players']; n = len(players)
    blinds = [float(x) for x in hand.get('blinds_or_straddles', [])]
    blinds = (blinds + [0.] * n)[:n]
    antes = [float(x) for x in hand.get('antes', [])]
    antes = (antes + [0.] * n)[:n]
    street_commit = blinds[:]
    total_commit = [blinds[i] + antes[i] for i in range(n)]
    folded = set(); street = 0; raises = 0
    records = {s: [] for s in STREETS}
    live_bets = {}
    for raw in hand['actions'][:decision_idx]:
        p = raw.split()
        if p[:2] == ['d', 'db']:
            street = min(street + 1, 3)
            street_commit = [0.] * n
            raises = 0; live_bets = {}
            continue
        if len(p) < 2 or not re.fullmatch(r'p\d+', p[0]):
            continue
        seat = int(p[0][1:]) - 1
        if not 0 <= seat < n: continue
        kind = p[1]
        pot_before = sum(total_commit)
        high = max(street_commit)
        if kind == 'f':
            folded.add(seat); label = 'folds'
            live_bets.pop(seat, None)
        elif kind == 'cc':
            add = max(0., high - street_commit[seat])
            street_commit[seat] += add; total_commit[seat] += add
            label = f'calls {fmt(add/bb)} BB' if add > 1e-8 else 'checks'
            if add > 1e-8:
                live_bets[seat] = {'seat': seat, 'amount_bb': street_commit[seat]/bb, 'label': f'Call {fmt(street_commit[seat]/bb)} BB'}
        elif kind == 'cbr' and len(p) >= 3:
            try: target = float(p[2])
            except ValueError: continue
            add = target - street_commit[seat]
            if add <= 0: continue
            street_commit[seat] = target; total_commit[seat] += add
            raises += 1
            if street == 0:
                verb = 'opens' if raises == 1 else ('3-bets' if raises == 2 else f'{raises+1}-bets')
            else:
                verb = 'bets' if raises == 1 else 'raises'
            label = f'{verb} to {fmt(target/bb)} BB'
            if street > 0:
                pct = 100 * add / pot_before if pot_before > 0 else None
                if raises == 1 and pct is not None:
                    label += f' ({fmt(pct)}% pot)'
                elif raises > 1:
                    label += f' (+{fmt(add/bb)} BB)'
            live_bets[seat] = {'seat': seat, 'amount_bb': target/bb, 'label': label}
        else:
            continue
        records[STREETS[street]].append({'seat': seat, 'player': players[seat], 'label': label, 'raw': raw})
    return {'street': STREETS[street], 'street_index': street,
            'records': records, 'folded': folded, 'live_bets': live_bets,
            'pot_bb': sum(total_commit)/bb, 'street_commit': street_commit,
            'to_call_bb': max(0., max(street_commit) - street_commit[hand['players'].index('Pluribus')]) / bb if 'Pluribus' in players else 0.}

def action_order(hand, hero, decision_idx, bb, positions=None):
    info = reconstruct(hand, decision_idx, bb)
    if info['to_call_bb'] > 1e-8:
        last = next((r for r in reversed(info['records'][info['street']]) if 'bets' in r['label'] or 'raises' in r['label'] or 'opens' in r['label']), None)
        who = last['player'] if last else 'an opponent'
        return f'Facing {fmt(info["to_call_bb"])} BB more to call after {who} acted.'
    # On a new postflop street, identify players behind hero using six-max
    # clockwise postflop order: SB, BB, UTG, HJ, CO, BTN.
    if info['street_index'] > 0 and positions and len(positions) == len(hand['players']) == 6:
        rank = {label: index for index, label in enumerate(SIX_MAX_POSTFLOP)}
        order = sorted((i for i in range(len(positions)) if i not in info['folded']),
                       key=lambda i: rank.get(canonical_position(positions[i], 6), 9))
        if hero in order:
            after = order[order.index(hero)+1:]
            if not info['records'][info['street']]:
                return f'You are first to act · {len(after)} opponent(s) behind you.' if not order[:order.index(hero)] else f'No bet yet · {len(after)} opponent(s) still to act after you.'
            return f'No bet to face · {len(after)} opponent(s) still to act after you.'
    return 'Action on you · no bet to call.'

def render_recap(hand, hero, decision_idx, bb, positions=None):
    import streamlit as st
    import html
    info = reconstruct(hand, decision_idx, bb)
    lines = []
    for street in STREETS[:info['street_index']+1]:
        events = info['records'][street]
        # Show all meaningful actions, not just last aggressor.
        summary = ' → '.join(f'{html.escape(str(r["player"]))} {html.escape(r["label"])}' for r in events)
        if not summary:
            summary = f'No action yet on {street.lower()}'
        lines.append(f'<div class="pb-recap-row"><b>{street}</b><span>{summary}</span></div>')
    lines.append(f'<div class="pb-recap-order">{html.escape(action_order(hand,hero,decision_idx,bb,positions))}</div>')
    css = '''<style>.pb-recap{border:1px solid #456b60;border-radius:10px;background:#142923;color:#f0f5f1;padding:9px 12px;margin:8px 0 15px;font-size:12px;line-height:1.6}.pb-recap-row{display:grid;grid-template-columns:63px 1fr;gap:9px;padding:4px 0;border-bottom:1px solid #29493f}.pb-recap-row b{color:#d8c17e}.pb-recap-order{font-weight:750;color:#c5ebd6;padding-top:7px}@media(max-width:600px){.pb-recap{font-size:11px}.pb-recap-row{grid-template-columns:56px 1fr;gap:6px}}</style>'''
    st.markdown(css+'<div class="pb-recap">'+''.join(lines)+'</div>',unsafe_allow_html=True)
    return info
