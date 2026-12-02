import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import handlogger as h
import mct_handlogger_supabase as m


class FakeStore:
    def __init__(self):
        self.state = None

    def get(self):
        return self.state

    def create(self, payload):
        if self.state is not None:
            return False
        self.state = {'version': 1, 'payload': payload}
        return True

    def update(self, expected_version, payload):
        if self.state['version'] != expected_version:
            raise m.SyncError('stale')
        new_version = expected_version + 1
        self.state = {'version': new_version, 'payload': payload}
        return new_version


def open_snapshot(path, store):
    connection = h.connect(path)
    h.upgrade_31(connection)
    return m.SyncedConnection(connection, store)


class TestPersistence(unittest.TestCase):
    def test_roundtrip_and_conflict(self):
        store = FakeStore()
        room = 'LiveHighStakes'
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            with closing(open_snapshot(root / 'writer.db', store)) as writer:
                player_id = h.seed_player(writer, 'StanleyTang', room)
                writer.commit()
                self.assertEqual(
                    writer.execute('SELECT name FROM players WHERE id=?', (player_id,)).fetchone()[0],
                    'Stanley Tang',
                )
                session_id = h.start_session(writer, room)
                h.record_seat_change(writer, session_id, 4, 'assign', player_id)
                hand_id = h.save_hand(writer, session_id, 'test', {'events': []}, 'Livestream/video')
                self.assertGreater(store.state['version'], 1)

                with closing(open_snapshot(root / 'reader.db', store)) as reader:
                    self.assertEqual(reader.execute('SELECT COUNT(*) FROM hands').fetchone()[0], 1)
                    self.assertEqual(
                        tuple(reader.execute('SELECT id, session_id, raw_text FROM hands').fetchone()),
                        (hand_id, session_id, 'test'),
                    )
                    self.assertEqual(
                        reader.execute('SELECT name FROM players WHERE id=?', (player_id,)).fetchone()[0],
                        'Stanley Tang',
                    )
                    self.assertIn(player_id, {player['id'] for player in h.room_roster(reader, room)})
                    self.assertEqual(
                        reader.execute(
                            'SELECT player_id FROM seats WHERE session_id=? AND seat=4', (session_id,)
                        ).fetchone()[0],
                        player_id,
                    )
                    winner = h.new_player(reader, 'TestPlayer', room)

                winner_version = store.state['version']
                with self.assertRaises(m.SyncError):
                    h.new_player(writer, 'StalePlayer', room)
                self.assertEqual(store.state['version'], winner_version)

                with closing(open_snapshot(root / 'fresh.db', store)) as fresh:
                    self.assertEqual(
                        fresh.execute('SELECT name FROM players WHERE id=?', (winner,)).fetchone()[0],
                        'TestPlayer',
                    )
                    self.assertIsNone(
                        fresh.execute("SELECT id FROM players WHERE name='StalePlayer'").fetchone()
                    )


if __name__ == '__main__':
    unittest.main()
