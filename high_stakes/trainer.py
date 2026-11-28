"""Read-only adapter for the High Stakes prediction room."""
import json
from pathlib import Path

def load_hands(workspace):
    folder = Path(workspace)/'published'
    version = (folder/'CURRENT').read_text().strip()
    with (folder/(version+'.jsonl')).open(encoding='utf-8') as source:
        return {hand['id']:hand for line in source if (hand := json.loads(line))}

def decisions(hands, player, minimum_bb=0, street_name=None, table_size=None, require_cards=True):
    for hand_id, hand in hands.items():
        if player not in hand['drill_players'] or table_size and len(hand['seats']) != table_size:
            continue
        hole_cards = hand['shown_cards'].get(player)
        if require_cards and not hole_cards:
            continue
        depth = max(hand['effective_stack_bb_by_postflop_opponent'].get(player, {}).values(), default=0)
        if depth < minimum_bb:
            continue
        board, history = [], []
        for street_index, street in enumerate(hand['streets']):
            board.extend(street['cards'])
            history.append(dict(street=street['street'], starting_pot_bb=street['pot_bb'], actions=[]))
            for action_index, action in enumerate(street['actions']):
                if action.get('player') == player and (not street_name or street_name == street['street']):
                    yield dict(
                        decision_id=f'{hand_id}:{street_index}:{action_index}', player=player,
                        hole_cards=hole_cards, board=board.copy(), effective_bb=depth,
                        seats=hand['seats'], history=[dict(s, actions=s['actions'].copy()) for s in history],
                    )
                history[-1]['actions'].append(action)

def reveal(hands, decision_id):
    hand_id, street_index, action_index = decision_id.split(':')
    hand = hands[hand_id]
    return dict(action=hand['streets'][int(street_index)]['actions'][int(action_index)],
                source_urls=hand['source_urls'])
