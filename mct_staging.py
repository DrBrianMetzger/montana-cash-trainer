"""Loopback test launcher and explicit hosted staging checks for MCT."""

import argparse
from dataclasses import dataclass, field
from functools import lru_cache
import ipaddress
import json
import os
from pathlib import Path
import re
from shutil import which
import subprocess
import sys
from threading import Lock


ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / 'staging' / 'fixtures'
MARKER = '.mct-staging-data-v1'
DATA_FILES = ('trainer.sqlite3', 'handlogger.sqlite3', 'mct_evidence.sqlite3', 'mct_solvers.sqlite3')


class StagingError(RuntimeError):
    """Safe, user-visible staging validation error."""


@dataclass(frozen=True)
class StagingConfig:
    mode: str
    data_dir: Path
    candidate_sha: str
    store: object = field(default=None, repr=False)


_active = None
_network_lock = Lock()
_network_guard_active = False


def active_config():
    return _active


def database_path(filename, default):
    return _active.data_dir / filename if _active else default


def project_refs(environment):
    staging = environment.get('MCT_HANDLOGGER_STAGING_PROJECT_REF', '')
    protected = environment.get('MCT_HANDLOGGER_PRODUCTION_PROJECT_REF', '')
    if (not re.fullmatch(r'[a-z0-9]{20}', staging) or not re.fullmatch(r'[a-z0-9]{20}', protected)
            or staging == protected):
        raise StagingError('Set distinct approved staging and protected production project references.')
    return staging, protected


@lru_cache(maxsize=1)
def checkout_sha():
    try:
        return subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=ROOT, stderr=subprocess.DEVNULL, text=True,
        ).strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise StagingError('Staging requires a Git checkout and a readable candidate commit.') from exc


def tracked_checkout_is_clean():
    try:
        changes = subprocess.check_output(
            ['git', 'status', '--porcelain', '--untracked-files=no'],
            cwd=ROOT, stderr=subprocess.DEVNULL, text=True,
        )
        return not changes
    except (OSError, subprocess.CalledProcessError) as exc:
        raise StagingError('Could not verify staging checkout status.') from exc


def verify_candidate(candidate):
    if not re.fullmatch(r'[a-f0-9]{40}', candidate or '') or candidate != checkout_sha():
        raise StagingError('Staging candidate must be the full SHA of checkout HEAD.')


def data_directory(value):
    path = Path(value or '')
    if not path.is_absolute() or path != path.resolve():
        raise StagingError('Staging requires an absolute, resolved data directory.')
    if path == ROOT or path in ROOT.parents or ROOT in path.parents:
        raise StagingError('Staging data must be outside the application checkout.')
    return path


def verify_data_directory(path):
    marker = path / MARKER
    if not marker.is_file() or marker.is_symlink() or marker.read_text(encoding='utf-8') != 'mct-staging-data-v1\n':
        raise StagingError('Prepare the dedicated staging data directory before starting the app.')
    for filename in DATA_FILES:
        if not (path / filename).is_file():
            raise StagingError('Staging data directory is missing its initialized database files.')
        for suffix in ('', '-wal', '-shm', '-journal'):
            member = path / (filename + suffix)
            if member.is_symlink() or (member.exists() and (not member.is_file() or member.stat().st_nlink != 1)):
                raise StagingError('Staging database files must be ordinary files in the data directory.')


def configure(environment, read_snapshot_key, has_legacy_secrets):
    if environment.get('MCT_DEPLOYMENT_ENV') != 'staging':
        raise StagingError('MCT_DEPLOYMENT_ENV must identify staging.')
    mode = environment.get('MCT_STAGING_MODE')
    if mode not in ('local', 'supabase'):
        raise StagingError('MCT_STAGING_MODE must be local or supabase.')
    if any(name in environment for name in ('SUPABASE_URL', 'SUPABASE_KEY')):
        raise StagingError('Remove shared Supabase settings from the staging environment.')
    sha = environment.get('MCT_STAGING_CANDIDATE_SHA')
    verify_candidate(sha)
    path = data_directory(environment.get('MCT_STAGING_DATA_DIR'))
    verify_data_directory(path)
    storage_mode = environment.get('MCT_HANDLOGGER_STORAGE', 'local')
    if mode == 'local':
        if storage_mode != 'local' or any(environment.get(name) for name in (
            'MCT_HANDLOGGER_STAGING_PROJECT_REF', 'MCT_HANDLOGGER_PRODUCTION_PROJECT_REF',
            'MCT_HANDLOGGER_STAGING_KEY',
        )):
            raise StagingError('Local staging cannot enable a remote HandLogger store.')
        return StagingConfig(mode, path, sha)
    project_refs(environment)
    if storage_mode != 'staging-snapshot':
        raise StagingError('Supabase staging requires the dedicated HandLogger snapshot mode.')
    if not tracked_checkout_is_clean():
        raise StagingError('Hosted staging requires a clean tracked checkout of the candidate.')
    if has_legacy_secrets():
        raise StagingError('Remove shared Supabase secrets from the staging app.')
    from mct_handlogger_supabase import SyncError, configured_staging_store
    try:
        store = configured_staging_store(environment, read_snapshot_key, scoped_transport=True)
    except SyncError as exc:
        raise StagingError(str(exc)) from exc
    return StagingConfig(mode, path, sha, store)


def _is_loopback(value):
    if value in ('localhost', 'ip6-localhost', None):
        return True
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False


def _block_external_network(event, arguments):
    if event in ('socket.getaddrinfo', 'socket.gethostbyname', 'socket.gethostbyname_ex'):
        host = arguments[0]
    elif event == 'socket.getnameinfo':
        host = arguments[0][0]
    elif event in ('socket.connect', 'socket.sendto'):
        address = arguments[1]
        if not isinstance(address, tuple):
            return
        host = address[0]
    else:
        return
    if not _is_loopback(host):
        raise OSError('External networking is disabled in local MCT staging.')


def activate(config):
    global _active, _network_guard_active
    if config.mode == 'local':
        with _network_lock:
            if not _network_guard_active:
                sys.addaudithook(_block_external_network)
                _network_guard_active = True
    _active = config


def _initialize_fixtures(path):
    from contextlib import closing

    import handlogger
    from hand_history import HandHistory
    from solver_repository import SolverRepository
    from training_db import TrainingDB

    TrainingDB(path / 'trainer.sqlite3', cloud_enabled=False)
    HandHistory(path / 'mct_evidence.sqlite3')
    with closing(SolverRepository(path / 'mct_solvers.sqlite3').conn):
        pass

    fixture = json.loads((FIXTURES / 'handlogger.json').read_text(encoding='utf-8'))
    with closing(handlogger.connect(path / 'handlogger.sqlite3')) as connection:
        handlogger.upgrade_31(connection)
        now = handlogger.utc()
        connection.executemany(
            'INSERT INTO players VALUES (?,?,0,?)',
            [(player['id'], player['name'], now) for player in fixture['selection_players']],
        )
        connection.executemany(
            'INSERT INTO player_rooms VALUES (?,?)',
            [(player['id'], player['room']) for player in fixture['selection_players']],
        )
        connection.execute('INSERT INTO players VALUES (?,?,0,?)',
                           (fixture['player_id'], fixture['player_name'], handlogger.utc()))
        connection.execute('INSERT INTO player_rooms VALUES (?,?)',
                           (fixture['player_id'], fixture['room']))
        connection.execute('INSERT INTO sessions(id,room,created_at) VALUES (?,?,?)',
                           (fixture['session_id'], fixture['room'], handlogger.utc()))
        connection.executemany('INSERT INTO seats(session_id,seat,active) VALUES (?,?,1)',
                               [(fixture['session_id'], seat) for seat in range(1, 10)])
        handlogger.record_seat_change(connection, fixture['session_id'], fixture['seat'],
                                     'assign', fixture['player_id'])
        handlogger.save_logged_hand(connection, fixture['hand_id'], fixture['session_id'],
                                    fixture['notes'], {'events': fixture['events']}, 'synthetic fixture')


def prepare_directory(value, candidate):
    verify_candidate(candidate)
    path = data_directory(value)
    path.mkdir(parents=True, exist_ok=True)
    if (path / MARKER).exists():
        verify_data_directory(path)
        return path
    if any(path.iterdir()):
        raise StagingError('Use a new empty directory for staging initialization.')
    _initialize_fixtures(path)
    (path / MARKER).write_text('mct-staging-data-v1\n', encoding='utf-8')
    return path


def migration_command(environment):
    if environment.get('MCT_DEPLOYMENT_ENV') != 'staging' or environment.get('MCT_STAGING_MODE') != 'supabase':
        raise StagingError('Schema application requires explicit Supabase staging mode.')
    staging, protected = project_refs(environment)
    if any(environment.get(name) for name in (
        'PGSERVICE', 'PGSERVICEFILE', 'PGHOSTADDR', 'PGPASSWORD', 'PGOPTIONS',
    )):
        raise StagingError('Remove PostgreSQL connection overrides; use the approved staging PGPASSFILE or prompt.')
    psql = which('psql')
    if not psql:
        raise StagingError('Install the PostgreSQL client before applying the staging schema.')
    connection = f'host=db.{staging}.supabase.co port=5432 dbname=postgres user=postgres sslmode=verify-full'
    return [psql, '-X', '--dbname', connection, '-v', 'deployment=staging',
            '-v', f'staging_ref={staging}', '-v', f'protected_ref={protected}', '-f',
            str(ROOT / 'staging' / 'migrations' / '001_handlogger_snapshot.sql')]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir')
    parser.add_argument('--candidate')
    parser.add_argument('--port', type=int, default=8501)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--prepare-only', action='store_true')
    group.add_argument('--apply-handlogger-schema', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.apply_handlogger_schema:
            subprocess.run(migration_command(os.environ), check=True)
            return
        if not 1 <= args.port <= 65535:
            raise StagingError('Choose a valid loopback server port.')
        if (ROOT / '.streamlit' / 'secrets.toml').exists():
            raise StagingError('Use a checkout without a project Streamlit secrets file for local staging.')
        path = prepare_directory(args.data_dir, args.candidate)
        if args.prepare_only:
            print(f'Prepared staging data directory {path}')
            return
        staging_home = path / 'home'
        if staging_home.is_symlink():
            raise StagingError('Staging HOME must be a directory inside the staging data directory.')
        staging_home.mkdir(exist_ok=True)
        # Start Streamlit without inherited secrets, proxies, or application settings.
        environment = {
            'PATH': os.defpath,
            'HOME': str(staging_home),
            'MCT_DEPLOYMENT_ENV': 'staging',
            'MCT_STAGING_MODE': 'local',
            'MCT_STAGING_DATA_DIR': str(path),
            'MCT_STAGING_CANDIDATE_SHA': args.candidate,
            'PYTHONDONTWRITEBYTECODE': '1',
        }
        os.chdir(ROOT)
        os.execve(sys.executable, [sys.executable, '-m', 'streamlit', 'run', 'staging_app.py',
                                 '--server.headless=true', '--server.address=127.0.0.1',
                                 f'--server.port={args.port}', '--browser.gatherUsageStats=false',
                                 '--server.fileWatcherType=none'], environment)
    except StagingError as exc:
        parser.exit(2, f'{exc}\n')
    except (OSError, subprocess.CalledProcessError):
        parser.exit(2, 'The staging operation could not be completed. Check the authorized target and local setup.\n')


if __name__ == '__main__':
    main()
