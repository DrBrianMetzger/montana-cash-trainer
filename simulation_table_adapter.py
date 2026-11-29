"""Bridge MCT Simulation Lab decision snapshots into the shared Pluribus visual table.

The adapter constructs a pre-decision PHH-like record from *known* actions only.
It does not invent a showdown, future opponent response, or board cards.
"""
from pluribus_table import render_pluribus_table

SEATS = ('SB', 'BB', 'UTG', 'HJ', 'CO', 'BTN')


def simulation_snapshot(spot):
    hero_position = spot['hero']
    hero_index = SEATS.index(hero_position)
    actions = [f'd dh p{hero_index + 1} {"".join(spot["cards"])}']
    # Forced blinds are supplied separately; only voluntary actions go here.
    actions.append('p3 f')  # UTG folds in the current spot generator.
    actions.append('p4 cc' if spot['limp'] else 'p4 f')
    for position in ('CO', 'BTN'):
        if position == hero_position:
            break
        actions.append(f'p{SEATS.index(position) + 1} f')
    # SB/BB hero decisions follow folds from CO and BTN. The current generator
    # does not explicitly model BTN when hero is SB/BB; preserve its stated
    # folded path without inventing any extra voluntary contributions.
    if hero_position in ('SB', 'BB'):
        for position in ('CO', 'BTN'):
            action = f'p{SEATS.index(position) + 1} f'
            if action not in actions:
                actions.append(action)
    hand = {
        'players': ['Opponent SB', 'Opponent BB', 'Opponent UTG',
                    'Helena limp-caller', 'Opponent CO', 'Opponent BTN'],
        'starting_stacks': [float(spot['depth'])] * 6,
        'blinds_or_straddles': [0.5, 1.0, 0.0, 0.0, 0.0, 0.0],
        'antes': [0.0, float(spot.get('ante', 0.0)), 0.0, 0.0, 0.0, 0.0],
        'actions': actions,
    }
    hand['players'][hero_index] = 'YOU'
    return hand, hero_index


def render_simulation_table(spot):
    hand, hero = simulation_snapshot(spot)
    render_pluribus_table(hand, hero, len(hand['actions']), bb=1.0,
                          show_positions=True, show_chips=True,
                          positions_override=list(SEATS))
