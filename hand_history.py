"""Separate append-only training evidence ledger with explicit source provenance.
Works alongside existing TrainingDB without altering its backup schema.
"""
from __future__ import annotations
import json, sqlite3, uuid
from datetime import datetime,timezone
from pathlib import Path
from mct_staging import database_path

SOURCES={'helena_drill','pokerbench','pluribus','montana_live','simulated_table','solver'}

def utcnow(): return datetime.now(timezone.utc).isoformat()

class HandHistory:
    def __init__(self,path=None):
        self.path=str(path or database_path('mct_evidence.sqlite3', Path(__file__).with_name('mct_evidence.sqlite3')))
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS evidence (id TEXT PRIMARY KEY, created_utc TEXT NOT NULL, source TEXT NOT NULL, hand_id TEXT, category TEXT, payload TEXT NOT NULL)')
            db.execute('CREATE INDEX IF NOT EXISTS evidence_source_idx ON evidence(source)')
    def connect(self):
        db=sqlite3.connect(self.path,timeout=10)
        db.row_factory=sqlite3.Row
        return db
    def add(self,source,payload,category='',hand_id=None,event_id=None):
        if source not in SOURCES: raise ValueError('Unsupported evidence source')
        if not isinstance(payload,dict): raise ValueError('Payload must be an object')
        identifier=event_id or uuid.uuid4().hex
        with self.connect() as db:
            db.execute('INSERT OR IGNORE INTO evidence VALUES (?,?,?,?,?,?)',
                (identifier,utcnow(),source,hand_id,category,json.dumps(payload,ensure_ascii=False)))
        return identifier
    def rows(self,source=None):
        if source and source not in SOURCES: raise ValueError('Unsupported source')
        with self.connect() as db:
            q='SELECT * FROM evidence'+(' WHERE source=?' if source else '')+' ORDER BY created_utc,id'
            rows=db.execute(q,(source,) if source else ()).fetchall()
        return [{**dict(r),'payload':json.loads(r['payload'])} for r in rows]
    def backup(self): return json.dumps({'format':'mct-evidence','version':1,'records':self.rows()},ensure_ascii=False,indent=2)
    def restore(self,blob):
        data=json.loads(blob)
        if data.get('format')!='mct-evidence' or data.get('version')!=1 or not isinstance(data.get('records'),list): raise ValueError('Invalid evidence backup')
        rows=data['records']
        for r in rows:
            if not isinstance(r,dict) or r.get('source') not in SOURCES or not isinstance(r.get('payload'),dict) or not isinstance(r.get('id'),str): raise ValueError('Invalid evidence row')
        with self.connect() as db:
            for r in rows:
                db.execute('INSERT OR IGNORE INTO evidence VALUES (?,?,?,?,?,?)',(r['id'],r.get('created_utc') or utcnow(),r['source'],r.get('hand_id'),r.get('category',''),json.dumps(r['payload'],ensure_ascii=False)))
        return len(rows)
