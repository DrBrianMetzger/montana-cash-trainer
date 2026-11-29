"""Provisional Helena behavioral assumptions, NOT measured player-pool data."""
from dataclasses import dataclass
from collections import Counter

@dataclass(frozen=True)
class HelenaAssumptions:
    river_top_pair_call: float = 0.75
    river_ordinary_bet_max_pot_fraction: float = 0.75
    nut_flush_draw_chase: float = 0.75
    missed_draw_check: float = 0.90
    missed_draw_fold: float = 0.90

DEFAULT_ASSUMPTIONS = HelenaAssumptions()
RANK_VALUE = {r: i + 2 for i, r in enumerate('23456789TJQKA')}


def top_pair_medium_kicker(hole, board):
    """Conservative definition: exactly one pair, made with one hole card matching
    highest board rank, other hole card 8-J. Excludes paired boards and stronger hands.
    """
    if len(board) != 5 or len(hole) != 2:
        return False
    board_values = [RANK_VALUE[c[0]] for c in board]
    if len(set(board_values)) != 5:
        return False
    highest = max(board_values)
    hole_values = [RANK_VALUE[c[0]] for c in hole]
    matches = [i for i, v in enumerate(hole_values) if v == highest]
    if len(matches) != 1:
        return False
    kicker = hole_values[1 - matches[0]]
    if not 8 <= kicker <= 11:
        return False
    # Exclude made straights/flushes and other stronger hands.
    from simulation_3a_engine import evaluate
    return evaluate(hole + board)[0] == 1


def nut_flush_draw(hole, board):
    """Four cards of a suit across hole+board with suited ace in hole.
    Not a made flush. On flop/turn only. Handles one-card and two-card draws.
    """
    if len(board) not in (3, 4) or len(hole) != 2:
        return False
    for suit in 'shdc':
        if 'A' + suit not in hole:
            continue
        n = sum(c[1] == suit for c in hole + board)
        if n == 4:
            return True
    return False


def decide_helena_rule(hole, board, street, to_call, pot_before_call,
                       rng, assumptions=DEFAULT_ASSUMPTIONS):
    """Return (action, rule_id) or (None, None).
    Frequency applies only to eligible calls, not every hand.
    A failed frequency roll folds, giving the specified conditional call rate.
    """
    if to_call <= 0:
        return None, None
    if street == 'River' and top_pair_medium_kicker(hole, board):
        fraction = to_call / max(1, pot_before_call)
        if fraction <= assumptions.river_ordinary_bet_max_pot_fraction:
            if rng.random() < assumptions.river_top_pair_call:
                return 'Call', 'H01'
            return 'Fold', 'H01'
    if street in ('Flop', 'Turn') and nut_flush_draw(hole, board):
        if rng.random() < assumptions.nut_flush_draw_chase:
            return 'Call', 'H02'
        return 'Fold', 'H02'
    return None, None

# H03: passive missed nut-flush-draw behavior (provisional assumptions).
def missed_nut_flush_draw_no_showdown(hole, board):
    """Held nut flush draw on turn, missed on river, now only high card.

    Do not apply to made pairs/straights/flushes or other showdown hands.
    """
    if len(board) != 5 or not nut_flush_draw(hole, board[:4]):
        return False
    from simulation_3a_engine import evaluate
    return evaluate(hole + board)[0] == 0


def decide_helena_h03(hole, board, street, to_call, rng,
                       assumptions=DEFAULT_ASSUMPTIONS):
    """Return (action, rule_id). A 10% alternative is 'Bluff' or 'Call'."""
    if street != 'River' or not missed_nut_flush_draw_no_showdown(hole, board):
        return None, None
    if to_call > 0:
        return ('Fold' if rng.random() < assumptions.missed_draw_fold else 'Call'), 'H03'
    return ('Check' if rng.random() < assumptions.missed_draw_check else 'Bluff'), 'H03'
