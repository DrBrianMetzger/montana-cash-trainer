import json
import sys
import types
import unittest
from pathlib import Path

# Only pure rendering helpers are exercised without a Streamlit server.
sys.modules.setdefault('streamlit', types.ModuleType('streamlit'))
sys.path.insert(0, str(Path(__file__).parent))
from high_stakes_visual import _board_through, _layout, _seat_status, format_action

class TestHighStakes(unittest.TestCase):
    def test_seed(self):
        seed = Path(__file__).parent / 'high_stakes' / 'seed' / 'hands.jsonl'
        with seed.open(encoding='utf-8') as stream:
            hands = [json.loads(x) for x in stream if x.strip()]
        self.assertEqual(len(hands), 411)
        self.assertTrue(any('PR0DIGY' in h['drill_players'] for h in hands))
    def test_board_visibility(self):
        board = ['As','Kh','Qc','2d','3c']
        for street, n in [('preflop',0),('flop',3),('turn',4),('river',5)]:
            self.assertEqual(len(_board_through({'street':street,'board':board})), n)
    def test_anonymous_fold(self):
        seats=[{'player':'A'},{'player':'B'}]
        self.assertEqual(_seat_status(seats,[{'actions':[{'action':'fold','count':1}]}]),set())
        self.assertIn('anonymous',format_action({'action':'fold','count':1}))
    def test_raise_size(self):
        self.assertEqual(format_action({'player':'Joe','action':'raise','amount_bb':8}), 'Joe raises to 8 BB')
    def test_layout(self):
        for n in range(2,11):
            points=_layout(n)
            self.assertEqual(len(points),n)
            self.assertTrue(all(0<x<100 and 0<y<100 for x,y in points))

if __name__=='__main__': unittest.main()
