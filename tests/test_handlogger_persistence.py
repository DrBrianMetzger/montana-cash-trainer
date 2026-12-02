from contextlib import closing
from copy import deepcopy
import json

import pytest
from streamlit.testing.v1 import AppTest

import handlogger
from mct_handlogger_supabase import (
    SnapshotStore, SyncConflictError, SyncError, configured_staging_store, dump, restore,
)


class FakeSnapshotStore:
    def __init__(self):
        self.state = None
        self.lose_confirmation = False

    def get(self):
        return deepcopy(self.state)

    def create(self, payload):
        assert self.state is None
        self.state = {'version': 1, 'payload': deepcopy(payload)}
        return True

    def update(self, expected_version, payload):
        if self.state['version'] != expected_version:
            raise SyncConflictError('stale')
        version = expected_version + 1
        self.state = {'version': version, 'payload': deepcopy(payload)}
        if self.lose_confirmation:
            raise SyncError('confirmation lost')
        return version


def synthetic_hand(player_id):
    return {
        'events': [
            {'type': 'action', 'street': 'preflop', 'player_id': player_id,
             'player': 'Synthetic Player', 'action': 'raise', 'amount': 12, 'seat': 1},
            {'type': 'board', 'street': 'flop', 'cards': ['As', 'Kd', '2h']},
            {'type': 'action', 'street': 'flop', 'player_id': player_id,
             'player': 'Synthetic Player', 'action': 'check', 'seat': 1},
        ]
    }


def test_remote_recovery_retry_and_atomic_hand_decisions():
    store = FakeSnapshotStore()
    room = "Cat's Paw"
    with closing(handlogger.open_handlogger(store)) as writer:
        player_id = handlogger.new_player(writer, 'Synthetic Player', room)
        session_id = handlogger.start_session(writer, room)
        handlogger.record_seat_change(writer, session_id, 1, 'assign', player_id)
        parsed = synthetic_hand(player_id)
        store.lose_confirmation = True
        with pytest.raises(SyncError, match='confirmation lost'):
            handlogger.save_logged_hand(writer, 'draft-1', session_id, 'notes', parsed, 'synthetic')
        assert writer.execute('SELECT COUNT(*) FROM hands').fetchone()[0] == 0

    store.lose_confirmation = False
    confirmed_version = store.state['version']
    with closing(handlogger.open_handlogger(store)) as reopened:
        assert handlogger.lineup(reopened, session_id)[1] == player_id
        assert any(player['id'] == player_id for player in handlogger.room_roster(reopened, room))
        row = reopened.execute('SELECT session_id,parsed_json FROM hands WHERE id=?', ('draft-1',)).fetchone()
        assert row['session_id'] == session_id
        assert json.loads(row['parsed_json']) == parsed
        assert handlogger.save_logged_hand(reopened, 'draft-1', session_id, 'notes', parsed, 'synthetic') == 2
        assert store.state['version'] == confirmed_version
        assert reopened.execute('SELECT COUNT(*) FROM hand_decisions').fetchone()[0] == 2
        board = reopened.execute(
            'SELECT decision_json FROM hand_decisions WHERE hand_id=? AND ordinal=2', ('draft-1',)
        ).fetchone()[0]
        assert json.loads(board)['board'] == ['As', 'Kd', '2h']

        with pytest.raises(ValueError, match='different saved hand'):
            handlogger.save_logged_hand(reopened, 'draft-1', session_id, 'changed notes', parsed, 'synthetic')
        assert handlogger.save_logged_hand(reopened, 'draft-2', session_id, 'notes', parsed, 'synthetic') == 2
        assert reopened.execute('SELECT COUNT(*) FROM hands').fetchone()[0] == 2
        assert reopened.execute('SELECT COUNT(*) FROM hand_decisions').fetchone()[0] == 4


def test_stale_save_does_not_overwrite_confirmed_hand():
    store = FakeSnapshotStore()
    with closing(handlogger.open_handlogger(store)) as setup:
        player_id = handlogger.new_player(setup, 'Synthetic Player', 'Helena')
        session_id = handlogger.start_session(setup, 'Helena')
    parsed = synthetic_hand(player_id)

    with closing(handlogger.open_handlogger(store)) as winner, closing(handlogger.open_handlogger(store)) as stale:
        handlogger.save_logged_hand(winner, 'winner', session_id, 'confirmed', parsed, 'synthetic')
        with pytest.raises(SyncConflictError):
            handlogger.save_logged_hand(stale, 'stale', session_id, 'unconfirmed', parsed, 'synthetic')
        assert stale.execute('SELECT COUNT(*) FROM hands').fetchone()[0] == 0

    with closing(handlogger.open_handlogger(store)) as reopened:
        assert [row['id'] for row in reopened.execute('SELECT id FROM hands')] == ['winner']


def test_seat_move_is_published_in_one_snapshot():
    store = FakeSnapshotStore()
    with closing(handlogger.open_handlogger(store)) as connection:
        player_id = handlogger.new_player(connection, 'Synthetic Player', 'Helena')
        session_id = handlogger.start_session(connection, 'Helena')
        handlogger.record_seat_change(connection, session_id, 1, 'assign', player_id)
        version = store.state['version']
        handlogger.record_seat_change(connection, session_id, 2, 'assign', player_id)
        assert store.state['version'] == version + 1

    with closing(handlogger.open_handlogger(store)) as reopened:
        assert handlogger.lineup(reopened, session_id)[1] is None
        assert handlogger.lineup(reopened, session_id)[2] == player_id
        assert reopened.execute('SELECT COUNT(*) FROM seat_changes').fetchone()[0] == 3


def test_snapshot_restore_failure_rolls_back_every_table():
    with closing(handlogger.open_handlogger(FakeSnapshotStore())) as source:
        tables = json.loads(handlogger.export_31(source))['tables']
    with closing(handlogger.connect(':memory:')) as target:
        handlogger.upgrade_31(target)
        original = dump(target)
        broken = deepcopy(tables)
        broken['seat_changes'].append({'unknown_column': 'synthetic'})
        with pytest.raises(SyncError, match='columns'):
            restore(target, broken)
        assert dump(target) == original
        assert target.execute('PRAGMA foreign_keys').fetchone()[0] == 1
        restore(target, tables)
        assert dump(target) == tables


def test_staging_guard_stops_before_reading_secrets():
    def forbidden():
        pytest.fail('Invalid or local configuration read the staging secret')

    stage = 'stagingstage12345678'
    production = 'productionproduction'
    env = {
        'MCT_HANDLOGGER_STORAGE': 'staging-snapshot',
        'MCT_DEPLOYMENT_ENV': 'staging',
        'MCT_HANDLOGGER_STAGING_PROJECT_REF': stage,
        'MCT_HANDLOGGER_PRODUCTION_PROJECT_REF': production,
    }
    assert configured_staging_store({}, forbidden) is None
    with pytest.raises(SyncError, match='isolated staging'):
        configured_staging_store(dict(env, MCT_DEPLOYMENT_ENV='production'), forbidden)
    with pytest.raises(SyncError, match='distinct'):
        configured_staging_store(dict(env, MCT_HANDLOGGER_PRODUCTION_PROJECT_REF=stage), forbidden)
    store = configured_staging_store(env, lambda: 'fake-staging-key')
    assert isinstance(store, SnapshotStore)
    assert store.url == f'https://{stage}.supabase.co/rest/v1/mct_handlogger_state'


@pytest.mark.acceptance
def test_handlogger_render_retains_draft_after_ambiguous_snapshot_save(monkeypatch):
    store = FakeSnapshotStore()
    monkeypatch.setattr(handlogger, 'configured_staging_store', lambda *_: store)
    source = 'from handlogger import render_handlogger\nrender_handlogger()'
    app = AppTest.from_string(source).run()
    assert not app.exception

    app.text_area[0].set_value('Unconfirmed synthetic note').run()
    store.lose_confirmation = True
    next(button for button in app.button if button.label == 'Save hand → Next hand').click().run()
    assert not app.exception
    assert not app.success
    assert any('could not be confirmed' in error.value for error in app.error)
    assert app.text_area[0].value == 'Unconfirmed synthetic note'

    store.lose_confirmation = False
    next(button for button in app.button if button.label == 'Save hand → Next hand').click().run()
    assert not app.exception
    assert any('staging snapshot' in message.value for message in app.success)
    assert len(store.state['payload']['hands']) == 1
    assert store.state['payload']['hands'][0]['raw_text'] == 'Unconfirmed synthetic note'
