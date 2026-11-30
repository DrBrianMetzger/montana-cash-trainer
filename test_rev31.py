import unittest,tempfile,sys,types
from pathlib import Path
try:import streamlit
except ImportError:sys.modules['streamlit']=types.ModuleType('streamlit')
import handlogger as h
class Rev31(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.c=h.connect(Path(self.tmp.name)/'db.sqlite');h.upgrade_31(self.c)
  self.sid=h.current_session(self.c,"Cat's Paw")
  self.ids={p['name']:p['id'] for p in h.room_roster(self.c,"Cat's Paw")}
 def tearDown(self):self.c.close();self.tmp.cleanup()
 def test_stacks_replacements_audit(self):
  h.record_seat_change(self.c,self.sid,1,'assign',self.ids['Logan'])
  h.record_seat_change(self.c,self.sid,1,'stack',new_stack=400)
  self.assertEqual(h.seat_status(self.c,self.sid)[1]['stack_estimate'],400)
  h.record_seat_change(self.c,self.sid,1,'stack',new_stack=0)
  h.record_seat_change(self.c,self.sid,1,'replace',self.ids['Penn'],300)
  seat=h.seat_status(self.c,self.sid)[1]
  self.assertEqual((seat['player_id'],seat['stack_estimate']),(self.ids['Penn'],300))
  self.assertEqual(self.c.execute('SELECT count(*) FROM seat_changes').fetchone()[0],4)
  self.assertIn('seat_changes',h.export_31(self.c))
 def test_no_duplicate_seat(self):
  h.record_seat_change(self.c,self.sid,1,'assign',self.ids['Peter'])
  h.record_seat_change(self.c,self.sid,2,'assign',self.ids['Peter'])
  self.assertIsNone(h.seat_status(self.c,self.sid)[1]['player_id'])
 def test_high_stakes_no_required_stacks(self):
  sid=h.current_session(self.c,'OnlineHighStakes')
  pid=next(p['id'] for p in h.room_roster(self.c,'OnlineHighStakes') if p['name']=='PrOdigy')
  h.record_seat_change(self.c,sid,3,'assign',pid)
  self.assertIsNone(h.seat_status(self.c,sid)[3]['stack_estimate'])
if __name__=='__main__':unittest.main()
