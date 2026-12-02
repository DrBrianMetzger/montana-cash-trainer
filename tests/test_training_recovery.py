import json
import sqlite3

import pytest
import streamlit as st

from training_db import TrainingDB


@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setattr(st, 'secrets', {})
    return TrainingDB(tmp_path / 'training.sqlite3')


def test_local_backup_excludes_cloud_and_legacy_round_trip(database, tmp_path):
    class UnexpectedNetwork:
        def __getattr__(self, name):
            pytest.fail(f'Unexpected cloud operation: {name}')

    session = database.start_session('pluribus_prediction')
    assert database.save_prediction(session, 'synthetic|1', 'Fold', 'Fold', 'Flop')
    database.save_reference({'id': 'synthetic-reference', 'image_b64': 'Zm9v'})
    database.cloud = UnexpectedNetwork()
    backup = json.loads(database.backup())
    assert backup.pop('scope') == 'training-sqlite'
    restored = TrainingDB(tmp_path / 'restored.sqlite3')
    restored.cloud = UnexpectedNetwork()
    assert restored.restore(json.dumps(backup)) == 5
    assert restored.restore(backup) == 0
    assert json.loads(restored.backup())['tables'] == backup['tables']


@pytest.mark.parametrize('damage', ['invalid_value', 'id_collision', 'hand_key_collision', 'interrupt'])
def test_restore_rolls_back_entire_merge(database, damage):
    session = database.start_session('pluribus_prediction')
    assert database.save_prediction(session, 'synthetic|2', 'Fold', 'Fold', 'Turn')
    before = database.backup()
    incoming = json.loads(before)
    incoming['tables']['sessions'].append({'id': 'new-session', 'source': 'pluribus_prediction'})
    prediction = incoming['tables']['pluribus_predictions'][0]

    if damage == 'invalid_value':
        prediction['guess'] = ['Fold']
    elif damage == 'id_collision':
        prediction['guess'] = 'Bet / raise'
    elif damage == 'hand_key_collision':
        prediction['id'] = 'different-id'
    else:
        with database.connect() as conn:
            conn.execute("""CREATE TRIGGER interrupt_restore BEFORE INSERT ON progress
                            BEGIN SELECT RAISE(ABORT, 'synthetic interrupt'); END""")
        incoming['tables']['progress'].append({'id': 'new-score', 'value': 1.5})

    with pytest.raises((ValueError, sqlite3.Error)):
        database.restore(incoming)
    assert database.backup() == before


def test_historical_cloud_projection_is_rejected_without_partial_import(database):
    incoming = json.loads(database.backup())
    incoming.pop('scope')
    incoming['tables']['sessions'].append({'id': 'no-partial-import'})
    incoming['tables']['pluribus_predictions'].append({'id': 'remote', 'confidence': 4})
    with pytest.raises(ValueError, match='operator recovery'):
        database.restore(incoming)
    assert database.rows('sessions') == []


@pytest.mark.parametrize(('table', 'row', 'message'), [
    ('pluribus_predictions', {'id': 'bad-prediction'}, 'hand key'),
    ('personas', {'id': 'bad-profile', 'profile': '{}'}, 'persona profile'),
    ('gto_references', {'id': 'wrong-id', 'data': '{"id":"other-id"}'}, 'reference identity'),
])
def test_restore_rejects_rows_the_application_cannot_reopen(database, table, row, message):
    incoming = json.loads(database.backup())
    incoming['tables']['sessions'].append({'id': 'no-partial-import'})
    incoming['tables'][table].append(row)

    with pytest.raises(ValueError, match=message):
        database.restore(incoming)
    assert database.rows('sessions') == []
    assert database.rows(table) == []
