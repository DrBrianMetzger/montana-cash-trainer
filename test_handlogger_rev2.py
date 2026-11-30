import tempfile,unittest,sys,types
try:
    import streamlit
except ImportError:
    sys.modules["streamlit"]=types.ModuleType("streamlit")
from pathlib import Path
from handlogger import (connect,upgrade,players,new_player,start_session,assign,lineup,positions,room_roster,canonical_player_name,
                        parse_v2,save_hand,make_decisions,export_v2,position_map_for_anchor)

class Rev2Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.c=connect(Path(self.tmp.name)/'test.sqlite')
        upgrade(self.c)
    def tearDown(self):
        self.c.close();self.tmp.cleanup()
    def test_seed_and_9_seats(self):
        names={p['name'] for p in players(self.c)}
        self.assertTrue({'Garrett Adelstein','Andrew Robl','Linus Loeliger','PrOdigy'}<=names)
        sid=start_session(self.c,'High Stakes')
        self.assertEqual(len(lineup(self.c,sid)),9)
    def test_separate_rosters_and_aliases(self):
        high={p['name'] for p in room_roster(self.c,'High Stakes')}
        montana={p['name'] for p in room_roster(self.c,"Cat's Paw")}
        self.assertTrue({'Garrett Adelstein','Andrew Robl','DavyJones','Biluzin','PrOdigy'} <= high)
        self.assertTrue({'Lisa Bolles','Ildar','WyattD','JoeHockey'} <= montana)
        self.assertNotIn('Trevor',high)
        self.assertNotIn('Garrett Adelstein',montana)
        self.assertEqual(canonical_player_name('Robl'),'Andrew Robl')
        self.assertEqual(canonical_player_name('LinusLlove'),'Linus Loeliger')
        self.assertEqual(canonical_player_name('MattBerkey'),'Matt Berkey')
        self.assertEqual(canonical_player_name('PatrickAntonius'),'Patrick Antonius')
    def test_high_stakes_alias_parser(self):
        known=room_roster(self.c,'High Stakes')
        parsed=parse_v2('PrOdigy opened to 1200. Robl raised to 4200. DavyJones folded.',known,{},None)
        actions=[e for e in parsed['events'] if e['type']=='action']
        self.assertEqual([e['player'] for e in actions],['PrOdigy','Andrew Robl','DavyJones'])
        self.assertEqual(actions[1]['action'],'three_bet')
    def test_anchor_positions(self):
        ids=[new_player(self.c,'Test '+str(i),'High Stakes') for i in range(8)]
        sid=start_session(self.c,'High Stakes')
        for i,pid in enumerate(ids,1):assign(self.c,sid,i,pid)
        button,pos,_=position_map_for_anchor(lineup(self.c,sid),ids[2],'LJ')
        self.assertIsNotNone(button)
        self.assertEqual(pos[ids[2]],'LJ')
    def test_parse_video_and_decisions(self):
        known=players(self.c);byname={p['name']:p['id'] for p in known}
        ids=[byname['Garrett Adelstein'],byname['Andrew Robl']]
        sid=start_session(self.c,'High Stakes')
        for i,pid in enumerate(ids,1):assign(self.c,sid,i,pid)
        raw='Garrett BTN opened to 2500. Robl BB called. Flop Kh 8d 4c. Robl checked. Garrett bet 1800. Robl raised to 7500. Garrett called.'
        parsed=parse_v2(raw,known,lineup(self.c,sid),button=1)
        actions=[e for e in parsed['events'] if e['type']=='action']
        self.assertEqual(len(actions),6)
        self.assertEqual([e['action'] for e in actions],['open','call','check','bet','raise','call'])
        self.assertEqual([e['street'] for e in actions],['preflop','preflop','flop','flop','flop','flop'])
        hid=save_hand(self.c,sid,raw,parsed,'Livestream/video',True)
        self.assertEqual(make_decisions(self.c,hid,parsed),6)
        self.assertIn('hand_decisions',export_v2(self.c))
    def test_no_invented_folds(self):
        known=players(self.c)
        parsed=parse_v2('Garrett opened 2500. Robl raised 8000.',known,{},None)
        self.assertFalse(any(e.get('action')=='fold' for e in parsed['events']))

if __name__=='__main__':unittest.main()
