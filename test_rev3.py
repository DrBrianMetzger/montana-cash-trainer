import tempfile,unittest
from pathlib import Path
import handlogger as h
class Rev3(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.c=h.connect(Path(self.t.name)/'db.sqlite');h.upgrade(self.c)
 def tearDown(self):self.c.close();self.t.cleanup()
 def test_rosters(self):
  self.assertEqual(len(h.CATSPAW_SEED),33)
  self.assertEqual(len(h.room_roster(self.c,"Cat's Paw")),34)
  self.assertEqual(len(h.room_roster(self.c,'Zebra')),2)
  self.assertTrue(any(p['name']=='Garrett Adelstein' for p in h.room_roster(self.c,'LiveHighStakes')))
  self.assertFalse(any(p['name']=='PrOdigy' for p in h.room_roster(self.c,'LiveHighStakes')))
  self.assertTrue(any(p['name']=='PrOdigy' for p in h.room_roster(self.c,'OnlineHighStakes')))
  self.assertFalse(any(p['name']=='Garrett Adelstein' for p in h.room_roster(self.c,'Helena')))
 def test_npc(self):
  h.ensure_npcs(self.c,'LiveHighStakes');h.ensure_npcs(self.c,'LiveHighStakes')
  self.assertEqual(len([p for p in h.room_roster(self.c,'LiveHighStakes') if p['name'].startswith('NPC')]),9)
  sid=h.current_session(self.c,'LiveHighStakes'); roster=h.room_roster(self.c,'LiveHighStakes')
  g=next(p for p in roster if p['name']=='Garrett Adelstein');n=next(p for p in roster if p['name']=='NPC1')
  h.assign(self.c,sid,1,g['id']);h.assign(self.c,sid,2,n['id'])
  parsed=h.parse_v2('Garrett opened 2500. NPC1 called. Flop Kh 8d 4c.',roster,h.lineup(self.c,sid),None)
  hid=h.save_hand(self.c,sid,'Garrett opened 2500. NPC1 called.',parsed,'Study')
  self.assertEqual(h.make_decisions(self.c,hid,parsed),1)
if __name__=='__main__':unittest.main()
