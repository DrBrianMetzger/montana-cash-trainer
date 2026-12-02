import pathlib
import tempfile

import handlogger as h


def test_roster_seats_and_indexing():
    with tempfile.TemporaryDirectory() as td:
        c=h.connect(pathlib.Path(td)/'db.sqlite3');h.upgrade_31(c)
        sid=h.current_session(c,"Cat's Paw")
        roster=h.room_roster(c,"Cat's Paw")
        assert len(roster)>=33
        assert any(x['name']=='NPC1' for x in (h.ensure_npcs(c,"Cat's Paw") or h.room_roster(c,"Cat's Paw")))
        pid=next(p['id'] for p in roster if p['name']=='Vincent Nguyen')
        h.record_seat_change(c,sid,5,'assign',pid)
        assert h.seat_status(c,sid)[5]['player_id']==pid
        h.record_seat_change(c,sid,5,'stack',new_stack=400)
        assert h.seat_status(c,sid)[5]['stack_estimate']==400
        parsed={'events':[{'type':'board','street':'flop','cards':['As','5d','7s']},{'type':'action','street':'flop','seat':5,'player_id':pid,'player':'Vincent Nguyen','position':None,'action':'check','amount':None}], 'warnings':[], 'parser_version':'3.5-structured'}
        hid=h.save_hand(c,sid,'',parsed,'Live observation',True)
        assert h.make_decisions(c,hid,parsed)==1
        assert c.execute('select count(*) from hands').fetchone()[0]==1
        print('Rev 3.5 database, roster, seat stack, structured event and indexing checks passed')
