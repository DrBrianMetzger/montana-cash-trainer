import unittest
from population_lab import rank, combos, new_hand, act
from unittest.mock import patch
class TestPopulation(unittest.TestCase):
 def test_wheel(self): self.assertEqual(rank(['As','2c','3d','4h','5s','Kd','Qc']),(4,5))
 def test_full_house(self): self.assertEqual(rank(['As','Ac','Ad','Kh','Ks','2d','3c']),(6,14,13))
 def test_cards(self):
  h=new_hand(.2);self.assertEqual(len(set(h['hero']+h['vill']+h['board'])),9)
 def test_fold_refund(self):
  h=new_hand(.2)
  with patch('population_lab.random.random',return_value=1):act(h,'0.75',.5,.1)
  self.assertTrue(h['done']);self.assertEqual(h['pot'],21);self.assertEqual(h['invest'],0)
 def test_checkdown(self):
  h=new_hand(.2)
  with patch('population_lab.random.random',return_value=1):
   for _ in range(3):act(h,'Check',.5,.1)
  self.assertTrue(h['done']);self.assertEqual(h['pot'],21)
if __name__=='__main__':unittest.main()
