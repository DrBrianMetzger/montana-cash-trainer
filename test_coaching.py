import unittest
from pluribus_coaching import coaching,legal_decision
HAND={"players":["A","Pluribus"],"blinds_or_straddles":[50,100],"antes":[0,0],"actions":["d dh p1 5h5s","d dh p2 AcAd","p1 cc","p2 cc","d db 7c8c9d","p1 cc","p2 cc","d db Ts","p1 cc","p2 cc"]}

class TestCoaching(unittest.TestCase):
 def test_no_showdown_decision(self):
  self.assertFalse(legal_decision('p1 sm AsAh'))
  self.assertFalse(legal_decision('d db 7c'))
  self.assertTrue(legal_decision('p1 cc'))
 def test_history_only_before_action(self):
  h=HAND; seat=1
  at=3
  c=coaching(h,seat,at,100)
  self.assertEqual(c['street'],'Preflop')
  self.assertEqual(c['board'],'Preflop')
  self.assertIn('pocket pair',c['hand_type'])
 def test_helena_label(self):
  h=HAND;seat=1
  c=coaching(h,seat,6,100)
  self.assertIn('not measured',c['helena'][0])
if __name__=='__main__':unittest.main()
