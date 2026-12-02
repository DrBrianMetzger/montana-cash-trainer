"""Canonical labels for confirmed six-handed tables."""

SIX_MAX_PREFLOP = ('UTG', 'HJ', 'CO', 'BTN', 'SB', 'BB')
SIX_MAX_POSTFLOP = SIX_MAX_PREFLOP[-2:] + SIX_MAX_PREFLOP[:-2]


def canonical_position(label, table_size):
    """Map a six-max alias for comparison or display without changing source data."""
    return 'UTG' if table_size == 6 and label == 'LJ' else label
