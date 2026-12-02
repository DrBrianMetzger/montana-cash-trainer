from contextlib import closing
import sqlite3

import pytest

import mct_staging as staging


SHA = 'e' * 40
STAGE_REF = 'a' * 20
PROD_REF = 'b' * 20


@pytest.fixture
def configuration(tmp_path, monkeypatch):
    monkeypatch.setattr(staging, 'checkout_sha', lambda: SHA)
    monkeypatch.setattr(staging, 'tracked_checkout_is_clean', lambda: True)
    data = staging.prepare_directory(str(tmp_path / 'staging-data'), SHA)
    return {
        'MCT_DEPLOYMENT_ENV': 'staging',
        'MCT_STAGING_MODE': 'local',
        'MCT_STAGING_DATA_DIR': str(data),
        'MCT_STAGING_CANDIDATE_SHA': SHA,
    }


def forbid_secret():
    pytest.fail('Invalid or loopback staging must not read deployment secrets')


def hosted(config):
    return dict(
        config,
        MCT_STAGING_MODE='supabase',
        MCT_HANDLOGGER_STORAGE='staging-snapshot',
        MCT_HANDLOGGER_STAGING_PROJECT_REF=STAGE_REF,
        MCT_HANDLOGGER_PRODUCTION_PROJECT_REF=PROD_REF,
    )


def test_local_staging_only_uses_marked_sqlite_and_reads_no_secrets(configuration):
    config = staging.configure(configuration, forbid_secret, forbid_secret)
    assert config.mode == 'local'
    assert config.store is None
    assert config.candidate_sha == SHA
    assert all((config.data_dir / name).is_file() for name in staging.DATA_FILES)

    with closing(sqlite3.connect(config.data_dir / 'handlogger.sqlite3')) as db:
        row = db.execute(
            "SELECT player_id FROM seats WHERE session_id=? AND seat=1",
            ('mct-staging-zebra-session',),
        ).fetchone()
        assert row == ('mct-staging-zebra-player',)
        assert db.execute('SELECT COUNT(*) FROM hands').fetchone() == (1,)
        assert db.execute(
            'SELECT p.id,p.name FROM players p JOIN player_rooms pr ON p.id=pr.player_id '
            "WHERE pr.room='Helena' AND p.id GLOB 'mct-staging-*' ORDER BY p.id"
        ).fetchall() == [
            ('mct-staging-helena-ada', 'Ada QA'),
            ('mct-staging-helena-bo', 'Bo QA'),
            ('mct-staging-helena-cy', 'Cy QA'),
        ]
        assert db.execute("SELECT COUNT(*) FROM sessions WHERE room='Helena'").fetchone() == (0,)

    assert staging.prepare_directory(str(config.data_dir), SHA) == config.data_dir
    with closing(sqlite3.connect(config.data_dir / 'handlogger.sqlite3')) as db:
        assert db.execute('SELECT COUNT(*) FROM hands').fetchone() == (1,)


@pytest.mark.parametrize(('change', 'message'), [
    ({'MCT_DEPLOYMENT_ENV': 'production'}, 'identify staging'),
    ({'MCT_STAGING_MODE': ''}, 'must be local or supabase'),
    ({'MCT_STAGING_CANDIDATE_SHA': '0' * 40}, 'full SHA'),
    ({'SUPABASE_URL': 'https://production.invalid'}, 'Remove shared'),
    ({'SUPABASE_KEY': 'placeholder'}, 'Remove shared'),
    ({'MCT_HANDLOGGER_STORAGE': 'staging-snapshot'}, 'cannot enable a remote'),
])
def test_invalid_local_configuration_stops_before_secrets(configuration, change, message):
    with pytest.raises(staging.StagingError, match=message):
        staging.configure(dict(configuration, **change), forbid_secret, forbid_secret)


def test_hosted_staging_requires_distinct_project_refs_before_secrets(configuration):
    env = hosted(configuration)
    env['MCT_HANDLOGGER_STAGING_PROJECT_REF'] = PROD_REF
    with pytest.raises(staging.StagingError, match='distinct approved'):
        staging.configure(env, forbid_secret, forbid_secret)


def test_hosted_staging_rejects_legacy_secrets_and_dirty_checkout(configuration, monkeypatch):
    with pytest.raises(staging.StagingError, match='shared Supabase secrets'):
        staging.configure(hosted(configuration), forbid_secret, lambda: True)
    monkeypatch.setattr(staging, 'tracked_checkout_is_clean', lambda: False)
    with pytest.raises(staging.StagingError, match='clean tracked checkout'):
        staging.configure(hosted(configuration), forbid_secret, forbid_secret)


def test_hosted_staging_only_builds_a_nonredirecting_approved_transport(configuration):
    config = staging.configure(hosted(configuration), lambda: 'synthetic-key', lambda: False)
    assert config.store.url == f'https://{STAGE_REF}.supabase.co/rest/v1/mct_handlogger_state'
    assert config.store._opener is not None
    assert any(type(handler).__name__ == 'RefuseRedirects' for handler in config.store._opener.handlers)
    assert 'synthetic-key' not in repr(config)


def test_sqlite_symlink_and_unmarked_directory_are_rejected(configuration, tmp_path):
    config = staging.configure(configuration, forbid_secret, forbid_secret)
    target = tmp_path / 'keep.sqlite3'
    target.write_text('keep this file')
    member = config.data_dir / 'trainer.sqlite3'
    member.unlink()
    member.symlink_to(target)
    with pytest.raises(staging.StagingError, match='ordinary files'):
        staging.configure(configuration, forbid_secret, forbid_secret)
    assert target.read_text() == 'keep this file'
    with pytest.raises(staging.StagingError, match='Prepare the dedicated'):
        staging.configure(
            dict(configuration, MCT_STAGING_DATA_DIR=str(tmp_path)),
            forbid_secret, forbid_secret,
        )


def test_loopback_network_guard_denies_external_resolution_and_connection():
    staging._block_external_network('socket.getaddrinfo', ('localhost', 8501))
    staging._block_external_network('socket.connect', (None, ('127.0.0.1', 8501)))
    with pytest.raises(OSError, match='disabled'):
        staging._block_external_network('socket.getaddrinfo', ('external.invalid', 443))
    with pytest.raises(OSError, match='disabled'):
        staging._block_external_network('socket.connect', (None, ('192.0.2.5', 443)))


def test_migration_only_builds_an_explicit_staging_command(configuration, monkeypatch):
    monkeypatch.setattr(staging, 'which', lambda name: '/mock/psql')
    with pytest.raises(staging.StagingError, match='explicit Supabase staging mode'):
        staging.migration_command(configuration)
    with pytest.raises(staging.StagingError, match='connection overrides'):
        staging.migration_command(dict(hosted(configuration), PGHOSTADDR='192.0.2.90'))
    command = staging.migration_command(hosted(configuration))
    assert command[:3] == ['/mock/psql', '-X', '--dbname']
    assert command[3] == f'host=db.{STAGE_REF}.supabase.co port=5432 dbname=postgres user=postgres sslmode=verify-full'
    assert command[-1].endswith('staging/migrations/001_handlogger_snapshot.sql')


def test_staging_does_not_consume_shared_cloud_credentials(tmp_path, monkeypatch):
    import streamlit as st
    from training_db import TrainingDB

    class ForbiddenSecrets:
        def get(self, *args, **kwargs):
            forbid_secret()

    monkeypatch.setattr(st, 'secrets', ForbiddenSecrets())
    database = TrainingDB(tmp_path / 'isolated.sqlite3', cloud_enabled=False)
    assert database.cloud is None
    assert database.rows('pluribus_predictions') == []
