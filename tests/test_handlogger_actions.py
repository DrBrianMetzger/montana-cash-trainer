import pytest

import handlogger
from handlogger_engine import append_action, replay_correction, street_status


@pytest.fixture
def connection(tmp_path):
    db = handlogger.connect(tmp_path / 'workflow.sqlite')
    handlogger.upgrade_31(db)
    try:
        yield db
    finally:
        db.close()


@pytest.mark.parametrize(('room', 'identities'), [
    ('LiveHighStakes', ('Garrett Adelstein', 'Mariano')),
    ('OnlineHighStakes', ('Linus Loeliger', 'PrOdigy')),
    ("Cat's Paw", ('Logan', 'Penn')),
])
def test_logger_seat_assignment_rejects_duplicate_without_changes(connection, room, identities):
    sid = handlogger.current_session(connection, room)
    roster = {p['name']: p['id'] for p in handlogger.room_roster(connection, room)}
    first, second = (roster[name] for name in identities)
    handlogger.record_seat_change(connection, sid, 1, 'assign', first, 400, reject_duplicate=True)
    handlogger.record_seat_change(connection, sid, 2, 'assign', second, 600, reject_duplicate=True)
    before = handlogger.seat_status(connection, sid)
    with pytest.raises(ValueError, match='already occupies S1'):
        handlogger.record_seat_change(connection, sid, 2, 'assign', first, reject_duplicate=True)
    handlogger.record_seat_change(connection, sid, 1, 'assign', first, reject_duplicate=True)
    assert handlogger.seat_status(connection, sid) == before
    changes = connection.execute('SELECT COUNT(*) FROM seat_changes WHERE session_id=?', (sid,)).fetchone()[0]
    assert changes == 2

    handlogger.record_seat_change(connection, sid, 1, 'empty')
    handlogger.record_seat_change(connection, sid, 3, 'assign', first, reject_duplicate=True)
    assert [handlogger.lineup(connection, sid)[n] for n in (1, 2, 3)] == [None, second, first]


@pytest.mark.parametrize(('seat_count', 'npc_count'), [(8, 9), (9, 9), (8, 2)])
def test_npc_fill_only_changes_enabled_vacancies(connection, seat_count, npc_count):
    room = "Cat's Paw"
    handlogger.ensure_npcs(connection, room, npc_count)
    sid = handlogger.current_session(connection, room)
    roster = {p['name']: p['id'] for p in handlogger.room_roster(connection, room)}
    handlogger.record_seat_change(connection, sid, 3, 'assign', roster['Logan'], 400)
    handlogger.record_seat_change(connection, sid, 5, 'assign', roster['NPC1'], 600)
    handlogger.toggle_dealt(connection, sid, 4)
    before = handlogger.seat_status(connection, sid)

    handlogger.fill_empty_npcs(connection, sid, range(1, seat_count + 1))
    after = handlogger.seat_status(connection, sid)
    assert all(after[seat] == before[seat] for seat in (3, 4, 5))
    occupied = [entry['player_id'] for entry in after.values() if entry['player_id']]
    assert len(set(occupied)) == len(occupied) == min(seat_count - 1, 1 + npc_count)
    assert bool(after[9]['player_id']) == (seat_count == 9)
    changes = connection.execute('SELECT COUNT(*) FROM seat_changes WHERE session_id=?', (sid,)).fetchone()[0]
    handlogger.fill_empty_npcs(connection, sid, range(1, seat_count + 1))
    assert handlogger.seat_status(connection, sid) == after
    assert connection.execute('SELECT COUNT(*) FROM seat_changes WHERE session_id=?', (sid,)).fetchone()[0] == changes


def test_correction_replays_compatible_entries_after_each_discard():
    seat_map = {n: str(n) for n in range(1, 5)}
    events = []
    capture = [('flop', 1, 'R'), ('flop', 2, 'C'), ('flop', 3, 'R'), ('flop', 4, 'C'),
               ('flop', 1, 'C'), ('flop', 2, 'F'), ('turn', 1, 'C')]
    for street, seat, action in capture:
        order, _ = street_status(events, seat_map, None, street)
        events = append_action(events, order, street, seat, action, str(seat), f'Player {seat}')
    original = [dict(event) for event in events]
    edited, discarded = replay_correction(events, seat_map, None, 0, 'check')

    # The orphaned call and raise no longer have an opening wager. Retained
    # records keep their original identity, kind, amount and capture metadata.
    assert [number for number, _ in discarded] == [1, 2, 3, 4]
    assert edited[0]['action'] == 'check'
    assert edited[1:] == original[5:]
    assert events == original


def test_correction_keeps_compatible_preflop_entries_with_their_amounts():
    seat_map = {1: 'one', 2: 'two', 3: 'three'}
    events = []
    for seat, shortcut in [(1, 'R'), (2, 'C'), (3, 'R'), (1, 'C'), (2, 'F')]:
        order, _ = street_status(events, seat_map, None, 'preflop')
        pid = seat_map[seat]
        events = append_action(events, order, 'preflop', seat, shortcut, pid, pid)
    events[0].update(amount=20, amount_observed=True)
    events[2].update(amount=70, amount_observed=True)
    edited, discarded = replay_correction(events, seat_map, None, 2, 'all_in')
    assert not discarded
    assert edited[:2] == events[:2]
    assert edited[2]['action'] == 'all_in'
    assert edited[2]['amount'] == 70
    assert edited[3:] == events[3:]

    edited, discarded = replay_correction(events, seat_map, None, 0, 'all_in')
    assert [number for number, _ in discarded] == [3]
    assert edited[0]['amount'] == 20
    assert edited[1:] == events[1:3] + events[4:]


def test_folded_button_and_all_in_stay_out_of_later_street_order():
    seat_map = {n: str(n) for n in range(1, 6)}
    order, _ = street_status([], seat_map, 3, 'preflop')
    events = append_action([], order, 'preflop', 1, 'C', '1', 'Player 1')
    events = append_action(events, order, 'preflop', 2, 'A', '2', 'Player 2')
    events = append_action(events, order, 'preflop', 3, 'F', '3', 'Player 3')
    later_order, _ = street_status(events, seat_map, 3, 'flop')
    assert later_order == [4, 5, 1]
