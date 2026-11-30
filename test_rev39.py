import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
sys.path.insert(0,str(Path(__file__).parent/'montana-cash-trainer-main'))
import types
sys.modules.setdefault("streamlit",types.ModuleType("streamlit"))
import handlogger as h
import mct_handlogger_supabase as m

class FakeStore:
    state=None
    def get(self):return self.state
    def create(self,payload):
        if self.state is not None:return False
        self.state={'version':1,'payload':payload};return True
    def update(self,v,payload):
        if self.state['version']!=v:raise m.SyncError('stale')
        self.state={'version':v+1,'payload':payload};return v+1

class TestPersistence(unittest.TestCase):
    def test_roundtrip_and_conflict(self):
        store=FakeStore()
        with tempfile.TemporaryDirectory() as td:
            c=h.connect(Path(td)/'a.db');h.upgrade_31(c)
            s=m.SyncedConnection(c,store)
            h.seed_player(s,'StanleyTang','LiveHighStakes');s.commit()
            pid=s.execute("SELECT id FROM players WHERE name='StanleyTang'").fetchone()['id']
            sid=h.start_session(s,'LiveHighStakes')
            h.record_seat_change(s,sid,4,'assign',pid)
            h.save_hand(s,sid,'test',{'events':[]},'Livestream/video')
            assert store.state['version']>1
            c2=h.connect(Path(td)/'b.db');h.upgrade_31(c2)
            s2=m.SyncedConnection(c2,store)
            self.assertEqual(s2.execute("SELECT COUNT(*) FROM hands").fetchone()[0],1)
            self.assertEqual(s2.execute("SELECT name FROM players WHERE id=?",(pid,)).fetchone()[0],'StanleyTang')
            self.assertEqual(s2.execute("SELECT player_id FROM seats WHERE session_id=? AND seat=4",(sid,)).fetchone()[0],pid)
            h.new_player(s2,'TestPlayer','LiveHighStakes')
            with self.assertRaises(m.SyncError):h.new_player(s,'StalePlayer','LiveHighStakes')
            s.close();s2.close()

if __name__=='__main__':unittest.main()
