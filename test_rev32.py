import tempfile,unittest
from pathlib import Path
from handlogger import connect,upgrade_31,seed_player,start_session,assign,seat_cycle_for_room,parse_with_seat_anchor,room_roster,positions,compact_position_reference

class Rev32(unittest.TestCase):
 def test_six_handed_anchor_without_button_tracking(self):
  with tempfile.TemporaryDirectory() as d:
   c=connect(Path(d)/'h.db');upgrade_31(c)
   sid=start_session(c,"Cat's Paw")
   names=['Logan','Ty','Jason','Rod','Dar','Penn']
   for i,n in enumerate(names,1):
    p=next(x for x in room_roster(c,"Cat's Paw") if x['name']==n)
    assign(c,sid,i,p['id'])
   sm=seat_cycle_for_room(c,sid,False)
   pmap,err=positions(sm,4)
   self.assertIsNone(err)
   # seat 1 UTG when button at 4 in six-handed table
   self.assertEqual(pmap[sm[1]],'UTG')
   parsed=parse_with_seat_anchor('Logan UTG opens 12. Ty calls.',room_roster(c,"Cat's Paw"),sm)
   self.assertEqual(parsed['inferred_button'],4)
   self.assertEqual(parsed['positions'][sm[1]],'UTG')
   c.close()
 def test_position_taxonomy(self):
  self.assertEqual(compact_position_reference(8),['UTG','UTG1','LJ','HJ','CO','BTN','SB','BB'])
  self.assertEqual(compact_position_reference(6),['UTG','HJ','CO','BTN','SB','BB'])
