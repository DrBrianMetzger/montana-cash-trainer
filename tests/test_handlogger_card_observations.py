"""HandLogger card capture and mixed-version recovery with local synthetic data."""

from contextlib import closing
from copy import deepcopy
import json
import subprocess
import sys

import pytest
from streamlit.testing.v1 import AppTest

import handlogger
from handlogger_cards import OBSERVATIONS_KEY, hole_observations, validate_hand_cards
from mct_handlogger_supabase import restore


def _parsed(observed, inferred):
    return {
        'events': [
            {'type': 'action', 'street': 'preflop', 'seat': 1, 'player_id': observed,
             'player': 'Synthetic First', 'action': 'raise', 'amount': 22},
            {'type': 'board', 'street': 'flop', 'cards': ['As', 'Jd', '4c']},
            {'type': 'action', 'street': 'flop', 'seat': 2, 'player_id': inferred,
             'player': 'Synthetic Second', 'action': 'check', 'amount': None},
        ],
        'table_snapshot': {
            '1': {'player_id': observed, 'dealt_in': True},
            '2': {'player_id': inferred, 'dealt_in': True},
        },
        'supplemental_notes': 'Synthetic user-authored note with a guessed hand.',
        OBSERVATIONS_KEY: hole_observations(
            {1: observed, 2: inferred}, {
                ('hole', 1, observed, 0): {'status': 'observed', 'card': 'Kh'},
                ('hole', 2, inferred, 1): {'status': 'inferred', 'inferred_card': '2d'},
                ('hole', 2, observed, 0): {'status': 'observed', 'card': '8h'},
            },
        ),
    }


@pytest.mark.parametrize('room', ['Helena', 'LiveHighStakes', 'OnlineHighStakes'])
def test_card_observations_keep_ids_notes_and_order_across_reopen_and_backup(tmp_path, room):
    source = tmp_path / 'source.sqlite'
    backup = tmp_path / 'backup.sqlite'
    with closing(handlogger.connect(source)) as writer:
        handlogger.upgrade_31(writer)
        observed = handlogger.new_player(writer, 'Synthetic First', room)
        inferred = handlogger.new_player(writer, 'Synthetic Second', room)
        sid = handlogger.start_session(writer, room)
        handlogger.record_seat_change(writer, sid, 1, 'assign', observed)
        handlogger.record_seat_change(writer, sid, 2, 'assign', inferred)
        parsed = _parsed(observed, inferred)
        legacy = deepcopy(parsed)
        del legacy[OBSERVATIONS_KEY]
        raw = parsed['supplemental_notes']
        assert handlogger.save_logged_hand(writer, 'old-hand', sid, raw, legacy, 'synthetic') == 2
        assert handlogger.save_logged_hand(writer, 'new-hand', sid, raw, parsed, 'synthetic') == 2
        assert handlogger.save_logged_hand(writer, 'new-hand', sid, raw, parsed, 'synthetic') == 2
        with closing(handlogger.connect(backup)) as native_backup:
            writer.backup(native_backup)
        tables = json.loads(handlogger.export_31(writer))['tables']

    for path in (source, backup):
        output = subprocess.check_output([
            sys.executable, '-c',
            'import sys\n'
            'from contextlib import closing\n'
            'from handlogger import connect, export_31\n'
            'with closing(connect(sys.argv[1])) as connection:\n'
            '    print(export_31(connection))',
            str(path),
        ], text=True, timeout=15)
        assert json.loads(output)['tables'] == tables

    with closing(handlogger.connect(':memory:')) as restored:
        handlogger.upgrade_31(restored)
        restore(restored, tables)
        rows = {
            row['id']: (row['session_id'], row['raw_text'], json.loads(row['parsed_json']))
            for row in restored.execute('SELECT * FROM hands')
        }
        assert rows == {'old-hand': (sid, raw, legacy), 'new-hand': (sid, raw, parsed)}
        assert parsed[OBSERVATIONS_KEY]['seats'] == [
            {'seat': 1, 'player_id': observed,
             'cards': [{'status': 'observed', 'card': 'Kh'}, {'status': 'unknown'}]},
            {'seat': 2, 'player_id': inferred,
             'cards': [{'status': 'unknown'}, {'status': 'inferred', 'inferred_card': '2d'}]},
        ]
        replay = [json.loads(row['decision_json']) for row in restored.execute(
            'SELECT decision_json FROM hand_decisions WHERE hand_id=? ORDER BY ordinal', ('new-hand',),
        )]
        assert [(item['player_id'], item['action'], item['amount'], item['board']) for item in replay] == [
            (observed, 'raise', 22, []), (inferred, 'check', None, ['As', 'Jd', '4c']),
        ]


@pytest.mark.parametrize('case, message', [
    ('board_duplicate', 'already recorded'),
    ('hole_duplicate', 'already recorded'),
    ('inferred_as_observed', 'Invalid hole-card observation'),
    ('wrong_player', 'captured seat and player'),
])
def test_structured_card_validation_rejects_invalid_observations(case, message):
    parsed = _parsed('one', 'two')
    seats = parsed[OBSERVATIONS_KEY]['seats']
    if case == 'board_duplicate':
        seats[0]['cards'][0]['card'] = 'As'
    elif case == 'hole_duplicate':
        seats[1]['cards'][1]['inferred_card'] = 'Kh'
    elif case == 'inferred_as_observed':
        seats[1]['cards'][1] = {'status': 'inferred', 'card': '2d'}
    else:
        seats[0]['player_id'] = 'two'
    with pytest.raises(ValueError, match=message):
        validate_hand_cards(parsed)


@pytest.mark.acceptance
def test_board_slots_follow_street_and_preserve_cards_and_notes(tmp_path, monkeypatch):
    database = tmp_path / 'table.sqlite'
    monkeypatch.setattr(handlogger, 'database_path', lambda *_: database)
    app = AppTest.from_string(
        'from handlogger import render_handlogger\nrender_handlogger()',
    ).run()
    assert not app.exception

    def board_buttons():
        return [button for button in app.button if '_slot_' in (button.key or '')]

    def street():
        return next(group for group in app.get('button_group') if group.label == 'Street')

    assert not board_buttons()
    app.text_area[0].set_value('Synthetic incomplete hand').run()
    street().set_value('flop').run()
    assert len(board_buttons()) == 3
    board_buttons()[0].click().run()
    next(group for group in app.get('button_group') if group.label == 'Rank').set_value('A').run()
    next(button for button in app.button if button.key.endswith('_suit_s')).click().run()
    assert [button.label for button in board_buttons()] == ['A♠', '＋', '＋']
    street().set_value('turn').run()
    assert [button.label for button in board_buttons()] == ['A♠', '＋', '＋', '＋']
    street().set_value('river').run()
    assert len(board_buttons()) == 5
    street().set_value('preflop').run()
    assert not board_buttons()
    assert app.text_area[0].value == 'Synthetic incomplete hand'
    street().set_value('flop').run()
    assert board_buttons()[0].label == 'A♠'
    next(button for button in app.button if button.label == 'Save hand → Next hand').click().run()
    assert not app.exception
    with closing(handlogger.connect(database)) as reopened:
        saved = reopened.execute('SELECT raw_text, parsed_json FROM hands').fetchone()
    assert saved['raw_text'] == 'Synthetic incomplete hand'
    assert json.loads(saved['parsed_json'])['events'] == [
        {'type': 'board', 'street': 'flop', 'cards': ['As']},
    ]
