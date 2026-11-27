"""Conservative adapter for PokerBench instruction/output JSON/JSONL/CSV.
Does not assert that a single label represents a full mixed solver strategy.
"""
from __future__ import annotations
import csv, io, json, random, re

VALID = re.compile(r'^\s*(fold|check|call|bet|raise|all[ -]?in)\b',re.I)
MAX_ROWS=10000
MAX_BYTES=8_000_000

def normalize_action(text):
    if not isinstance(text,str): return None
    match=VALID.match(text)
    if not match: return None
    action=match.group(1).lower().replace(' ','-')
    if action=='all-in': action='all-in'
    return action

def load_sample(raw,filename,limit=MAX_ROWS):
    if len(raw)>MAX_BYTES: raise ValueError('File exceeds 8 MB; import a smaller sample for Streamlit')
    text=raw.decode('utf-8-sig')
    if filename.lower().endswith('.csv'):
        records=list(csv.DictReader(io.StringIO(text)))
    elif filename.lower().endswith('.jsonl'):
        records=[json.loads(line) for line in text.splitlines() if line.strip()]
    elif filename.lower().endswith('.json'):
        obj=json.loads(text); records=obj if isinstance(obj,list) else obj.get('rows',[])
    else: raise ValueError('Use CSV, JSONL, or JSON')
    if not isinstance(records,list): raise ValueError('Expected a list of records')
    if len(records)>limit: raise ValueError(f'Limit import to {limit} records')
    output=[]
    for i,r in enumerate(records):
        if not isinstance(r,dict): continue
        instruction=r.get('instruction'); answer=r.get('output')
        if not isinstance(instruction,str) or not isinstance(answer,str): continue
        action=normalize_action(answer)
        if not action: continue
        output.append({'id':f'pb-{i}','instruction':instruction[:8000],'reference':answer[:300],
                       'action':action,'source':'PokerBench single-label benchmark'})
    if not output: raise ValueError('No records with instruction and supported action output')
    return output

def sample_question(records,rng=None):
    return (rng or random.SystemRandom()).choice(records)
