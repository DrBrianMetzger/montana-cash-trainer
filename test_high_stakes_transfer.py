"""Regression for promoted Garrett hand; no Streamlit server required."""
import sys
import types
import unittest

try:
    import streamlit  # noqa: F401
except ImportError:
    sys.modules['streamlit'] = types.ModuleType('streamlit')
try:
    import helena_player_pool  # noqa: F401
except ImportError:
    module = types.ModuleType('helena_player_pool')
    module.clean_name = lambda name: name.strip()
    sys.modules['helena_player_pool'] = module

from high_stakes_log import build_promoted_hand

HAND = '''Game: 100/200, ante 200
Stacks:
Garrett BB: 377000
HJ: 15000
Preflop:
HJ raises to 600 with Jc9c
CO folds
BTN folds
SB folds
Garrett in BB raises to 2500 with AsQd
HJ calls
Flop: 6h 8h 7s
Garrett checks
HJ bets 2000
Garrett calls
Turn: Jd
Garrett checks
HJ bets 6000
Garrett folds'''

class TestTransfer(unittest.TestCase):
    def test_garrett_metadata_survives_promotion(self):
        hand, errors = build_promoted_hand({'id':'regression', 'player':'Garrett Adelstein', 'shorthand':HAND})
        self.assertFalse(errors, errors)
        seats = {s['player']:s for s in hand['seats']}
        self.assertEqual(seats['Garrett Adelstein']['stack_bb'], 1885)
        self.assertEqual(seats['Garrett Adelstein']['position'], 'BB')
        self.assertEqual(seats['HJ']['stack_bb'], 75)
        self.assertEqual(hand['effective_stack_bb_by_postflop_opponent']['Garrett Adelstein']['HJ'], 75)
        self.assertEqual((hand['small_blind'],hand['big_blind'],hand['ante']), (100,200,200))
        self.assertEqual(hand['shown_cards']['Garrett Adelstein'], ['As','Qd'])

if __name__ == '__main__': unittest.main()
