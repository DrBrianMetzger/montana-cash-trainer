import pytest

from handlogger import parse_v2
from pluribus_action_context import action_order
from pluribus_adaptive import priority, summarize_records
from pluribus_library import filter_rows
from pluribus_table import infer_positions
from simulation_3a_engine import Game


def test_legacy_library_position_and_aggressor_filters_preserve_rows():
    legacy = {'position': 'LJ', 'opponent_position': 'UTG'}
    current = {'position': 'UTG', 'opponent_position': 'LJ'}
    rows = [legacy, current]

    assert filter_rows(rows, position='UTG', opponent='UTG') == rows
    assert filter_rows(rows, position='LJ', opponent='LJ') == rows
    assert legacy == {'position': 'LJ', 'opponent_position': 'UTG'}
    assert current == {'position': 'UTG', 'opponent_position': 'LJ'}


def test_adaptive_groups_and_priorities_read_legacy_position_labels():
    legacy = {'position': 'LJ', 'opponent_position': 'LJ', 'street': 'Flop',
              'guess': 'Fold', 'actual': 'Check / call', 'confidence': 5}
    current = dict(legacy, position='UTG', opponent_position='UTG')
    stats = summarize_records([legacy, current])

    assert stats['position', 'UTG']['n'] == 2
    assert stats['opponent_position', 'UTG']['n'] == 2
    assert ('position', 'LJ') not in stats
    assert priority(legacy, stats) == priority(current, stats) > 1.0
    assert legacy['position'] == legacy['opponent_position'] == 'LJ'


def test_postflop_action_order_reads_both_labels():
    hand = {
        'players': ['SB', 'BB', 'Pluribus', 'HJ', 'CO', 'BTN'],
        'blinds_or_straddles': [1, 2, 0, 0, 0, 0],
        'actions': ['p3 cc', 'p4 f', 'p5 f', 'p6 cc', 'p1 f', 'p2 cc', 'd db 2c3d4h'],
    }
    canonical = infer_positions(hand)
    legacy = ['LJ' if label == 'UTG' else label for label in canonical]
    assert action_order(hand, 2, len(hand['actions']), 2, canonical) == (
        'No bet yet · 1 opponent(s) still to act after you.'
    )
    assert action_order(hand, 2, len(hand['actions']), 2, legacy) == action_order(
        hand, 2, len(hand['actions']), 2, canonical
    )


def test_table_position_requires_matching_first_action():
    hand = {'players': list('ABCDEF'), 'blinds_or_straddles': [1, 2, 0, 0, 0, 0],
            'actions': ['p4 f']}
    assert infer_positions(hand) is None


@pytest.mark.parametrize(('table_size', 'button', 'expected'), [(6, 4, 'UTG'), (7, 5, 'LJ')])
def test_handlogger_anchor_uses_table_size_without_changing_observation(table_size, button, expected):
    known = [{'name': f'TestPlayer{seat}', 'id': str(seat)} for seat in range(1, table_size + 1)]
    seat_map = {seat: str(seat) for seat in range(1, table_size + 1)}
    anchor = 1 if table_size == 6 else 2
    raw = f'TestPlayer{anchor} LJ opens 12.'

    for supplied_button in (None, button):
        parsed = parse_v2(raw, known, seat_map, button=supplied_button)
        assert parsed['inferred_button'] == button
        assert parsed['positions'][str(anchor)] == expected
        assert parsed['events'][0]['position'] == 'LJ'
        assert not any('Position conflict' in warning for warning in parsed['warnings'])


@pytest.mark.parametrize(('table_size', 'opening_positions'), [
    (4, ['CO']),
    (5, ['HJ', 'CO']),
    (6, ['UTG', 'HJ', 'CO']),
    (7, ['UTG+1', 'LJ', 'HJ', 'CO']),
    (8, ['UTG', 'UTG+1', 'LJ', 'HJ', 'CO']),
    (9, ['UTG'] * 6),
])
def test_simulation_keeps_existing_order_and_only_aliases_six_max(table_size, opening_positions):
    game = Game(stacks=[200] * table_size, seed=7)
    assert game.turn == 3
    assert [game._position(i) for i in range(3, table_size)] == opening_positions
