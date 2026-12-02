"""Optimistic-concurrency Supabase persistence for the MCT HandLogger SQLite model.

The existing UI and SQL queries operate on SQLite. Each connection hydrates from a
versioned remote snapshot; commits use compare-and-swap so stale sessions cannot
silently overwrite another device's changes. This is intended for one-user use,
not high-volume concurrent edits.
"""
import json
import re
from http.client import HTTPException
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener, urlopen
from urllib.error import HTTPError

TABLES = ('players','player_rooms','sessions','seats','hands','hand_decisions','seat_changes')

class SyncError(RuntimeError):
    pass


class SyncConflictError(SyncError):
    pass


def configured_staging_store(environ, read_key, *, scoped_transport=False):
    """Build the opt-in adapter without touching non-staging credentials."""
    mode = environ.get('MCT_HANDLOGGER_STORAGE', 'local')
    if mode == 'local':
        return None
    if mode != 'staging-snapshot' or environ.get('MCT_DEPLOYMENT_ENV') != 'staging':
        raise SyncError('HandLogger snapshot storage requires an isolated staging deployment.')
    staging_ref = environ.get('MCT_HANDLOGGER_STAGING_PROJECT_REF', '')
    production_ref = environ.get('MCT_HANDLOGGER_PRODUCTION_PROJECT_REF', '')
    if (staging_ref == production_ref or not re.fullmatch(r'[a-z0-9]{20}', staging_ref)
            or not re.fullmatch(r'[a-z0-9]{20}', production_ref)):
        raise SyncError('Configure distinct staging and production project references for HandLogger.')
    try:
        key = read_key()
    except (KeyError, FileNotFoundError):
        key = None
    if not isinstance(key, str) or not key.strip():
        raise SyncError('Configure the dedicated HandLogger staging key.')
    return SnapshotStore(f'https://{staging_ref}.supabase.co', key, scoped_transport=scoped_transport)


class RefuseRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class SnapshotStore:
    def __init__(self, url, key, *, scoped_transport=False):
        self._opener = build_opener(ProxyHandler({}), RefuseRedirects()) if scoped_transport else None
        self.url = url.rstrip('/') + '/rest/v1/mct_handlogger_state'
        self.key = key

    def request(self, method='GET', params=None, payload=None, prefer=None):
        url = self.url + ('?' + urlencode(params) if params else '')
        headers = {'apikey':self.key,'Authorization':'Bearer '+self.key,
                   'Content-Type':'application/json','Accept':'application/json'}
        if prefer: headers['Prefer'] = prefer
        body = json.dumps(payload).encode() if payload is not None else None
        try:
            open_request = self._opener.open if self._opener else urlopen
            with open_request(Request(url, data=body, headers=headers, method=method), timeout=15) as res:
                content = res.read()
                rows = json.loads(content)
        except HTTPError as exc:
            raise SyncError(f'HandLogger snapshot service returned HTTP {exc.code}.') from exc
        except (OSError, ValueError, HTTPException) as exc:
            raise SyncError('HandLogger snapshot response could not be confirmed.') from exc
        if not isinstance(rows, list) or len(rows) > 1 or any(not isinstance(row, dict) for row in rows):
            raise SyncError('Invalid HandLogger snapshot response.')
        return rows

    def get(self):
        rows=self.request(params={'id':'eq.primary','select':'version,payload','limit':'1'})
        return rows[0] if rows else None

    def create(self, payload):
        rows=self.request('POST',payload={'id':'primary','version':1,'payload':payload},
                          prefer='resolution=ignore-duplicates,return=representation')
        if rows and (rows[0].get('id') != 'primary' or rows[0].get('version') != 1):
            raise SyncError('HandLogger snapshot creation could not be confirmed.')
        return bool(rows)

    def update(self, expected_version, payload):
        version = expected_version + 1
        rows=self.request('PATCH',params={'id':'eq.primary','version':'eq.'+str(expected_version)},
                          payload={'version':version,'payload':payload},
                          prefer='return=representation')
        if not rows:
            raise SyncConflictError('HandLogger data changed in another session.')
        if rows[0].get('id') != 'primary' or rows[0].get('version') != version:
            raise SyncError('HandLogger snapshot update could not be confirmed.')
        return version


def dump(conn):
    out={}
    for table in TABLES:
        out[table]=[dict(r) for r in conn.execute('SELECT * FROM '+table)]
    return out


def restore(conn, data):
    """Hydrate the working database atomically in foreign-key order."""
    if not isinstance(data, dict) or set(data) != set(TABLES):
        raise SyncError('Invalid HandLogger snapshot tables.')
    with conn:
        for table in reversed(TABLES):
            conn.execute('DELETE FROM '+table)
        for table in TABLES:
            rows = data[table]
            if not isinstance(rows, list):
                raise SyncError('Invalid HandLogger snapshot rows.')
            allowed = {row['name'] for row in conn.execute('PRAGMA table_info('+table+')')}
            for row in rows:
                if not isinstance(row, dict) or not row or not row.keys() <= allowed:
                    raise SyncError('Invalid HandLogger snapshot columns.')
                conn.execute('INSERT INTO '+table+' ('+','.join(row)+') VALUES ('+','.join('?' for _ in row)+')',
                             tuple(row.values()))


class SyncedConnection:
    def __init__(self, conn, store):
        self._conn=conn
        self._store=store
        state=store.get()
        if state is None:
            initial=dump(conn)
            if store.create(initial):
                self._version=1
            else:
                state=store.get()
                if state is None:raise SyncError('Cannot initialize Supabase HandLogger state')
        if state is not None:
            if (not isinstance(state, dict) or type(state.get('version')) is not int
                    or state['version'] < 1 or 'payload' not in state):
                raise SyncError('Invalid HandLogger snapshot version.')
            restore(conn,state['payload'])
            self._version=state['version']
        self._last=json.dumps(dump(conn),sort_keys=True)

    def __getattr__(self,name):return getattr(self._conn,name)

    def commit(self):
        current=json.dumps(dump(self._conn),sort_keys=True)
        if current != self._last:
            self._version=self._store.update(self._version,json.loads(current))
            self._last=current
        self._conn.commit()

    def close(self):
        self._conn.close()


def attach(conn, url, key):
    return SyncedConnection(conn,SnapshotStore(url,key))
