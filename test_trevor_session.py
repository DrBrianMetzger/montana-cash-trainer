import unittest
from simulation_3a_engine import Game
from pathlib import Path
import ast
DEFAULT_STACKS=next(n.value for n in ast.parse((Path(__file__).parent/"simulation_3a_ui.py").read_text()).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="DEFAULT_STACKS" for t in n.targets))
DEFAULT_STACKS=ast.literal_eval(DEFAULT_STACKS)

class TrevorSessionTests(unittest.TestCase):
    def test_starting_stacks(self):
        self.assertEqual(DEFAULT_STACKS[1],200)
        self.assertEqual(DEFAULT_STACKS[7],60)
        g=Game(seed=2)
        self.assertEqual(g.players[1].stack+g.players[1].total,200)
        self.assertEqual(g.players[7].stack,60)
    def test_peak_drawdown(self):
        g=Game(seed=2)
        g.players[1].stack=600
        g.trevor_peak_profit=400
        self.assertEqual(g.trevor_session_summary()['current_profit'],400)
        g.players[1].stack=400
        self.assertEqual(g.trevor_session_summary()['drawdown'],200)
    def test_one_rebuy(self):
        g=Game(seed=2)
        g.finished=True;g.players[1].stack=0
        g.trevor_rebuy()
        self.assertEqual(g.players[1].stack,200)
        self.assertEqual(g.trevor_session_summary()['rebuys'],1)
        g.players[1].stack=0
        with self.assertRaises(ValueError):g.trevor_rebuy()
if __name__=='__main__':unittest.main()
