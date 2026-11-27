import unittest
from pluribus_metrics import summarize,weak_street,wilson_interval
import sys, types
sys.modules.setdefault('streamlit', types.SimpleNamespace(cache_data=lambda **kwargs: (lambda f:f)))
from pluribus_trainer import parse_hand, SAMPLE, player_action, street_at, board_at, action_class

class PluribusTests(unittest.TestCase):
    def test_sample(self):
        h=parse_hand(SAMPLE,'test')
        self.assertEqual(len(h['players']),6)
        self.assertEqual(player_action('p4 cbr 250'),(3,'cbr','250'))
        self.assertEqual(action_class('p4 cc'),'Check / call')
        self.assertEqual(street_at(h['actions'],0),'Preflop')
        self.assertEqual(street_at(h['actions'],15),'Flop')
        self.assertIn('Ks',board_at(h['actions'],15))
    def test_metrics_deduplicate(self):
        rows=[dict(hand_key='x',guess='Fold',actual='Fold',street='Flop',confidence=5),dict(hand_key='x',guess='Fold',actual='Fold',street='Flop',confidence=5),dict(hand_key='y',guess='Fold',actual='Bet / raise',street='River',confidence=2)]
        m=summarize(rows)
        self.assertEqual(m['overall']['n'],2)
        self.assertEqual(m['overall']['accuracy'],50)
        self.assertEqual(m['by_confidence'][5]['n'],1)
        self.assertIsNone(weak_street(m))
    def test_interval(self):
        self.assertEqual(wilson_interval(0,0),(None,None))
        self.assertTrue(wilson_interval(5,10)[0]<50<wilson_interval(5,10)[1])
if __name__=='__main__': unittest.main()
