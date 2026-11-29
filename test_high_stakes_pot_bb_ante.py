"""Single-player BB ante regression for the Garrett/HJ hand."""
import unittest
import sys
import types
try:
    import streamlit
except ImportError:
    sys.modules['streamlit'] = types.ModuleType('streamlit')
try:
    import helena_player_pool
except ImportError:
    module = types.ModuleType('helena_player_pool')
    module.clean_name = lambda x: x.strip()
    sys.modules['helena_player_pool'] = module
from high_stakes_log import build_promoted_hand
from high_stakes_pot import add_street_pots

class TestBBAntePot(unittest.TestCase):
    def test_folded_sb_and_bb_ante(self):
        streets = [
            {'street':'preflop','actions':[
                {'player':'HJ','action':'raise','amount_bb':3},
                {'player':'CO','action':'fold'}, {'player':'BTN','action':'fold'},
                {'player':'SB','action':'fold'},
                {'player':'Garrett Adelstein','action':'raise','amount_bb':12.5},
                {'player':'HJ','action':'call'}]},
            {'street':'flop','actions':[
                {'player':'Garrett Adelstein','action':'check'},
                {'player':'HJ','action':'bet','amount_bb':10},
                {'player':'Garrett Adelstein','action':'call'}]},
            {'street':'turn','actions':[
                {'player':'Garrett Adelstein','action':'check'},
                {'player':'HJ','action':'bet','amount_bb':30},
                {'player':'Garrett Adelstein','action':'fold'}]},
        ]
        seats=[{'player':'Garrett Adelstein','position':'BB'}, {'player':'HJ','position':'HJ'}]
        warnings=add_street_pots(streets,seats,200,100,200,'Game 100/200; BB ante 200')
        self.assertEqual(warnings, [])
        self.assertEqual([s['pot_bb'] for s in streets],[2.5,26.5,46.5])
    def test_full_hand_promotion(self):
        note = """Game: 100/200, BB ante 200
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
Garrett folds"""
        hand, errors = build_promoted_hand({'id':'garrett-bb-ante', 'player':'Garrett Adelstein', 'shorthand':note})
        self.assertFalse(errors, errors)
        self.assertEqual([s['pot_bb'] for s in hand['streets']], [2.5, 26.5, 46.5])
        self.assertEqual(hand['assumed_rake_bb'], 1.0)

    def test_ambiguous_ante_stays_unknown(self):
        streets=[{'street':'preflop','actions':[]}]
        warnings=add_street_pots(streets,[{'player':'BB','position':'BB'},{'player':'SB','position':'SB'}],200,100,200,'Game 100/200 ante 200')
        self.assertTrue(warnings)
        self.assertIsNone(streets[0].get('pot_bb'))

if __name__=='__main__': unittest.main()
