import random
import unittest
from pluribus_library import position_map,index_hand,filter_rows,choose_row

HAND={
 'players':['MrBlue','MrPink','Eddie','Pluribus','Bill','MrWhite'],
 'blinds_or_straddles':[50,100,0,0,0,0],
 'actions':['d dh p4 5h5s','p3 f','p4 cbr 250','p5 cbr 775','p6 cc','p4 cc','d db KsKc5d','p4 cc','p5 cc','p6 cbr 750','p4 cbr 2737']
}
class TestLibrary(unittest.TestCase):
 def test_positions(self):
  self.assertEqual(position_map(HAND)[3],'HJ')
  h=dict(HAND,blinds_or_straddles=[100,0,0,0,0,50])
  self.assertEqual(position_map(h)[0],'BB')
 def test_index(self):
  rows=index_hand(HAND,'97/32.phh')
  self.assertEqual(len(rows),4)
  self.assertEqual(rows[0]['position'],'HJ')
  self.assertEqual(rows[1]['spot'],'Facing a 3-bet')
  self.assertEqual(rows[1]['opponent_position'],'CO')
 def test_filters(self):
  rows=index_hand(HAND,'97/32.phh')
  self.assertEqual(len(filter_rows(rows,position='HJ',spot='Facing a 3-bet')),1)
 def test_random_no_repeat(self):
  rows=index_hand(HAND,'97/32.phh')
  first=choose_row(rows,set(),random.Random(1))
  second=choose_row(rows,{first['id']},random.Random(1))
  self.assertNotEqual(first['id'],second['id'])
if __name__=='__main__':unittest.main()
