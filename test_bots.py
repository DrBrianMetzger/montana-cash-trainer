import unittest, random
from helena_bots import evaluate, hand_features, decide, DecisionContext, PROFILES

class TestBots(unittest.TestCase):
    def test_hand_ranking(self):
        self.assertGreater(evaluate(['Ah','Kh','Qh','Jh','Th']), evaluate(['Ac','Ad','As','Ah','2c']))
        self.assertEqual(evaluate(['Ah','2c','3d','4s','5h'])[0],4)
        self.assertEqual(evaluate(['Ah','Ad','Ac','Kd','Ks'])[0],6)
        self.assertEqual(evaluate(['2h','3h','4h','5h','6h'])[0],8)
    def test_no_duplicate(self):
        with self.assertRaises(ValueError): evaluate(['Ah']*5)
    def test_jen17_open(self):
        c=DecisionContext(hole=('As','Kd'),legal_actions=('check','raise'),min_raise_to=4)
        d=decide(PROFILES['jen17'],c,random.Random(1))
        self.assertEqual(d.action,'raise'); self.assertEqual(d.amount,17)
    def test_short_stack_speculative_fold(self):
        c=DecisionContext(hole=('7h','6h'),pot=20,to_call=20,effective_stack=60,stack=60,legal_actions=('fold','call','raise'))
        self.assertEqual(decide(PROFILES['regular'],c,random.Random(1)).action,'fold')
    def test_postflop_two_pair(self):
        c=DecisionContext(hole=('9h','6c'),board=('9s','6d','4c'),pot=50,stack=150,to_call=0,legal_actions=('check','bet'))
        self.assertEqual(decide(PROFILES['iggy'],c,random.Random(1)).action,'bet')
    def test_draw(self):
        f=hand_features(['Ah','Kh'],['2h','7h','Qc'])
        self.assertTrue(f['flush_draw'])
    def test_legal_action_fallback(self):
        c=DecisionContext(hole=('Ah','Ad'),legal_actions=('check',),to_call=0)
        self.assertEqual(decide(PROFILES['trevor'],c,random.Random(1)).action,'check')

if __name__=='__main__': unittest.main()
