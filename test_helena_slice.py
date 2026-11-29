import unittest,random
from helena_bot import HelenaLimpCaller
from helena_isolation import run,trial,rank7
class Tests(unittest.TestCase):
 def test_bot_legal(self):
  for variant in ('tighter','baseline','stickier'):
   bot=HelenaLimpCaller(variant)
   for i in range(100):
    state={'legal_actions':['Call','Fold'],'situation':'facing_isolation','raise_to':14,'rng':random.Random(i)}
    self.assertIn(bot.decide(state)['action'],state['legal_actions'])
 def test_size_response(self):
  for v in ('tighter','baseline','stickier'):
   p=HelenaLimpCaller(v);self.assertGreater(p.call_probability(10),p.call_probability(18))
 def test_paired(self):
  self.assertEqual(run(20,42),run(20,42));self.assertEqual(len(run(20)),9)
 def test_hand_rank(self):
  self.assertGreater(rank7(['As','Ks','Qs','Js','Ts','2h','3c']),rank7(['2s','2h','2d','3c','3h','4s','5c']))
 def test_accounting(self):
  d=trial(1,HelenaLimpCaller());self.assertEqual(d[10]['gross'],23)
if __name__=='__main__':unittest.main()
