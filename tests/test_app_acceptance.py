import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.request import OpenerDirector

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import handlogger
import training_db

pytestmark = pytest.mark.acceptance
APP = Path(__file__).resolve().parents[1] / "app.py"
SYNTHETIC_HAND = """
variant = 'NT'
hand = 9001
players = ['Pluribus', 'Synthetic Opponent']
blinds_or_straddles = [1, 2]
starting_stacks = [200, 200]
actions = ['d dh p1 AsKd', 'd dh p2 QhJc', 'p1 cc', 'p2 cc',
           'd db 2c3d4h', 'p2 cbr 2', 'p1 f']
"""


@pytest.fixture
def isolated_app(tmp_path, monkeypatch):
    training_path = tmp_path / "training.sqlite3"
    logger_path = tmp_path / "handlogger.sqlite3"
    connect = handlogger.connect
    database = training_db.TrainingDB

    def offline(*args, **kwargs):
        pytest.fail("AppTest attempted an outbound HTTP request")

    class IsolatedTrainingDB(database):
        def __init__(self):
            super().__init__(training_path)

    monkeypatch.setattr(st, "secrets", {})
    monkeypatch.setattr(OpenerDirector, "open", offline)
    monkeypatch.setattr(training_db, "TrainingDB", IsolatedTrainingDB)
    monkeypatch.setattr(handlogger, "connect", lambda: connect(logger_path))
    return training_path


def run_app():
    app = AppTest.from_file(str(APP), default_timeout=20).run()
    assert not app.exception
    return app


def test_startup_and_sidebar_navigation(isolated_app):
    app = run_app()
    assert app.title[0].value == "♠ Montana Cash Game Trainer"
    assert app.sidebar.radio(key="navigation").value == "HandLogger"
    app.sidebar.radio(key="navigation").set_value("High Stakes Decision Lab").run()
    assert not app.exception
    assert any(header.value == "High Stakes Decision Lab" for header in app.header)


def test_handlogger_player_selection_save_and_reopen(isolated_app):
    app = run_app()
    name_field = next(widget for widget in app.text_input if widget.label == "Player name or nickname")
    name_field.set_value("Synthetic Player")
    next(button for button in app.button if button.label == "Add player").click().run()
    assert not app.exception
    picker = next(widget for widget in app.selectbox if widget.label == "Find / select player")
    picker.select("Synthetic Player").run()
    seat = next(widget for widget in app.pills if widget.label == "Seat")
    seat.set_value(1).run()
    assert not app.exception
    assert any("S1 Synthetic" in item.value for item in app.markdown)

    next(button for button in app.button if button.label == "Start Logging").click().run()
    app.text_area[0].set_value("Synthetic Player called; synthetic acceptance hand.").run()
    next(button for button in app.button if button.label == "Save hand → Next hand").click().run()
    assert not app.exception

    reopened = run_app()
    assert any(caption.value == "1 recent hands" for caption in reopened.caption)
    assert any("synthetic acceptance hand" in item.value for item in reopened.markdown)


def test_pluribus_reveal_at_hand_end_and_persist_once(isolated_app, monkeypatch):
    import pluribus_trainer

    sample = pluribus_trainer.parse_hand(SYNTHETIC_HAND, "Synthetic hand")
    monkeypatch.setattr(pluribus_trainer, "load_index", lambda: [])
    app = run_app()
    app.session_state["pb_hands"] = [sample]
    app.sidebar.radio(key="navigation").set_value("Pluribus Decision Lab").run()
    assert not app.exception
    assert not any("scorecard" in heading.value for heading in app.subheader)

    app.radio(key="pb_pred_0_0_0").set_value("Check / call")
    app.button(key="pb_submit_0_0").click().run()
    assert not app.exception
    assert not any("scorecard" in heading.value for heading in app.subheader)

    app.radio(key="pb_pred_0_0_1").set_value("Fold")
    app.button(key="pb_submit_0_1").click().run()
    assert not app.exception
    assert any("scorecard" in heading.value for heading in app.subheader)
    assert next(metric.value for metric in app.metric if metric.label == "Matched") == "2"
    app.run()
    assert not app.exception

    with closing(sqlite3.connect(isolated_app)) as db:
        assert db.execute("SELECT guess, actual FROM pluribus_predictions ORDER BY guess").fetchall() == [
            ("Check / call", "Check / call"),
            ("Fold", "Fold"),
        ]
