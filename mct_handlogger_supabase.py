"""Optimistic-concurrency Supabase persistence for the MCT HandLogger SQLite model.

The existing UI and SQL queries operate on SQLite. Each connection hydrates from a
versioned remote snapshot; commits use compare-and-swap so stale sessions cannot
silently overwrite another device's changes. This is intended for one-user use,
not high-volume concurrent edits.
"""
import json
import sqlite3
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

TABLES = ('players','player_rooms','sessions','seats','hands','hand_decisions','seat_changes')

class SyncError(RuntimeError):
    pass

class SnapshotStore:
    def __init__(self, url, key):
        self.url = url.rstrip('/') + '/rest/v1/mct_handlogger_state'
        self.key = key

    def request(self, method='GET', params=None, payload=None, prefer=None):
        url = self.url + ('?' + urlencode(params) if params else '')
        headers = {'apikey':self.key,'Authorization':'Bearer '+self.key,
                   'Content-Type':'application/json','Accept':'application/json'}
        if prefer: headers['Prefer'] = prefer
        body = json.dumps(payload).encode() if payload is not None else None
        try:
            with urlopen(Request(url, data=body, headers=headers, method=method), timeout=15) as res:
                content = res.read()
                return json.loads(content) if content else None
        except HTTPError as exc:
            detail=exc.read().decode(errors='replace')[:350]
            raise SyncError(f'Supabase HTTP {exc.code}: {detail}') from exc
        except URLError as exc:
            raise SyncError(f'Supabase unavailable: {exc.reason}') from exc

    def get(self):
        rows=self.request(params={'id':'eq.primary','select':'version,payload','limit':'1'}) or []
        return rows[0] if rows else None

    def create(self, payload):
        rows=self.request('POST',payload={'id':'primary','version':1,'payload':payload},
                          prefer='resolution=ignore-duplicates,return=representation') or []
        return bool(rows)

    def update(self, expected_version, payload):
        rows=self.request('PATCH',params={'id':'eq.primary','version':'eq.'+str(expected_version)},
                          payload={'version':expected_version+1,'payload':payload},
                          prefer='return=representation') or []
        if len(rows)!=1:
            raise SyncError('HandLogger data changed in another session. Reload the app before editing again; your local changes were NOT synced.')
        return expected_version+1


def dump(conn):
    out={}
    for table in TABLES:
        out[table]=[dict(r) for r in conn.execute('SELECT * FROM '+table)]
    return out


def restore(conn, data):
    # Explicit order respects foreign keys. All data comes from our private snapshot.
    if not isinstance(data,dict): raise SyncError('Invalid Supabase HandLogger snapshot')
    conn.execute('PRAGMA foreign_keys=OFF')
    try:
        for table in reversed(TABLES): conn.execute('DELETE FROM '+table)
        for table in TABLES:
            for row in data.get(table,[]):
                if not isinstance(row,dict): raise SyncError('Invalid row in '+table)
                allowed={r['name'] for r in conn.execute('PRAGMA table_info('+table+')')}
                cols=[k for k in row if k in allowed]
                if cols:
                    conn.execute('INSERT INTO '+table+' ('+','.join(cols)+') VALUES ('+','.join('?' for _ in cols)+')',
                                 tuple(row[k] for k in cols))
        conn.commit()
    finally:
        conn.execute('PRAGMA foreign_keys=ON')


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
            restore(conn,state['payload'])
            self._version=int(state['version'])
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
