"""Server-side Supabase REST persistence for personal MCT Pluribus predictions.
Never import this module in browser-side JavaScript or expose SUPABASE_KEY.
"""
import json
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError

class SupabaseStore:
    def __init__(self, url, key):
        self.url = url.rstrip('/') + '/rest/v1/mct_predictions'
        self.key = key

    def _request(self, method='GET', params=None, payload=None):
        url = self.url + ('?' + urlencode(params) if params else '')
        headers = {'apikey': self.key, 'Authorization': 'Bearer ' + self.key,
                   'Content-Type': 'application/json', 'Accept': 'application/json'}
        if method == 'POST':
            headers['Prefer'] = 'return=minimal'
        body = json.dumps(payload).encode('utf-8') if payload is not None else None
        try:
            with urlopen(Request(url, data=body, headers=headers, method=method), timeout=12) as response:
                data = response.read()
                return json.loads(data) if data else None
        except HTTPError as exc:
            detail = exc.read().decode('utf-8', errors='replace')[:300]
            raise RuntimeError(f'Supabase HTTP {exc.code}: {detail}') from exc
        except URLError as exc:
            raise RuntimeError(f'Supabase connection failed: {exc.reason}') from exc

    def all_predictions(self):
        rows = []
        offset = 0
        while True:
            batch = self._request(params={'select':'decision_id,created_at,trainer,hand_id,player,street,situation,predicted_action,recorded_action,correct,confidence,metadata',
                                          'trainer':'eq.pluribus', 'order':'created_at.asc', 'limit':1000, 'offset':offset}) or []
            rows.extend(batch)
            if len(batch) < 1000:
                break
            offset += 1000
        return rows

    def insert_if_absent(self, record):
        existing = self._request(params={'select':'id','trainer':'eq.pluribus',
                                         'decision_id':'eq.' + str(record['decision_id']), 'limit':1})
        if existing:
            return False
        self._request('POST', payload=record)
        return True


def remote_to_local(row):
    meta = row.get('metadata') or {}
    if not isinstance(meta, dict):
        meta = {}
    hand_key = meta.get('hand_key') or row.get('decision_id')
    return {'id':row.get('decision_id'), 'decision_id':row.get('decision_id'),
            'hand_key':hand_key, 'guess':row.get('predicted_action'),
            'actual':row.get('recorded_action'), 'street':row.get('street'),
            'created_utc':row.get('created_at'), 'confidence':row.get('confidence'),
            'position':meta.get('position'), 'spot':row.get('situation'),
            'opponent_position':meta.get('opponent_position'),
            'action_index':meta.get('action_index'), 'path':meta.get('path')}
