import tempfile, unittest
from pathlib import Path
from handlogger import connect, new_player, start_session, assign, lineup, positions, parse, save_hand, export_data

class Tests(unittest.TestCase):
 def test_registry_and_seats(self):
  with tempfile.TemporaryDirectory() as tmp:
   c=connect(Path(tmp)/'test.sqlite3');s=start_session(c,'Helena')
   t=new_player(c,'Test Trevor','Helena');i=new_player(c,'Test Iggy','Helena');d=new_player(c,'Test Diana','Helena')
   assign(c,s,1,t);assign(c,s,2,i);assign(c,s,3,d)
   self.assertEqual(lineup(c,s)[2],i)
   assign(c,s,4,i);self.assertIsNone(lineup(c,s)[2]);self.assertEqual(lineup(c,s)[4],i)
   p=parse('Test Trevor opened to 12 in LJ. Test Iggy raised to 35. Test Diana called.',[dict(x) for x in c.execute('SELECT * FROM players')])
   self.assertEqual([x['action'] for x in p['events']],['open','raise','call'])
   self.assertEqual(p['events'][0]['position'],'LJ')
   self.assertEqual(p['events'][1]['amount'],35)
   save_hand(c,s,'test',p,'Live observation')
   self.assertEqual(len(__import__('json').loads(export_data(c))['tables']['hands']),1)
   c.close()
 def test_positions(self):
  seats={i:str(i) for i in range(1,9)};seats[9]=None
  p,e=positions(seats,6)
  self.assertIsNone(e)
  self.assertEqual(p['6'],'BTN');self.assertEqual(p['7'],'SB');self.assertEqual(p['8'],'BB')
  self.assertEqual(p['3'],'LJ')
 def test_partial(self):
  p=parse('Trevor CO opened 12. Diana called in BB. Flop Js 8h 2c. Check Trevor bet 10. Diana fold', [{'name':'Trevor','id':'t'},{'name':'Diana','id':'d'}])
  self.assertIn('board',[x['type'] for x in p['events']])
  self.assertTrue(any(x.get('action')=='check' for x in p['events']))
  self.assertFalse(p['complete'])
if __name__=='__main__':unittest.main()
