"""Diagnose takara-ai/poker_hands source schema and importer rejection reasons.
Read-only: does not import or publish any hands or player identities.
"""
import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

DATASET = 'takara-ai/poker_hands'
FIELDS = ('variant','year','players','seat_count','seats','blinds_or_straddles','source_file','actions','starting_stacks','hand','venue')


def short(value, limit=160):
    if isinstance(value, (list, tuple)):
        return {'type': type(value).__name__, 'length': len(value), 'first_type': type(value[0]).__name__ if value else None}
    if isinstance(value, dict):
        return {'type':'dict','keys':list(value)[:15]}
    text = str(value)
    return text[:limit] + ('...' if len(text)>limit else '')


def inspect(rows, limit):
    stats = {k: Counter() for k in ('variant','year','source_file','source_file_has_25_50nl','player_count','seat_count','blinds_shape','actions_shape','first_failure')}
    examples = []
    scanned = 0
    for row in rows:
        scanned += 1
        for k in ('variant','year','source_file','seat_count'):
            stats[k][str(short(row.get(k), 100))] += 1
        src = str(row.get('source_file') or '').upper().replace('-','').replace('_','')
        stats['source_file_has_25_50nl'][str(any(x in src for x in ('25NLH','50NLH','25NL','50NL')))] += 1
        players = row.get('players')
        count = len(players) if isinstance(players, (list, tuple)) else None
        stats['player_count'][str(count)] += 1
        for k, name in [('blinds_or_straddles','blinds_shape'),('actions','actions_shape')]:
            val = row.get(k)
            shape = f'{type(val).__name__} len={len(val) if isinstance(val,(list,tuple)) else "n/a"}'
            stats[name][shape] += 1
        variant = str(row.get('variant') or '').lower()
        if not any(s in variant for s in ('no-limit','no limit','nlh')):
            reason = 'variant_not_recognized_as_no_limit'
        elif not any(s in variant for s in ('hold','nlh')):
            reason = 'variant_not_recognized_as_holdem'
        elif row.get('year') is not None and str(row.get('year')) != '2009':
            reason = 'year_not_2009'
        elif count is None or not 6 <= count <= 9:
            reason = 'player_count_not_6_to_9'
        elif not (row.get('blinds_or_straddles') or []):
            reason = 'missing_blinds'
        elif not any(x in src for x in ('25NLH','50NLH','25NL','50NL')):
            reason = 'source_filename_does_not_contain_25nl_50nl'
        elif not row.get('actions'):
            reason = 'missing_actions'
        else:
            reason = 'passes_preliminary_filters'
        stats['first_failure'][reason] += 1
        if len(examples) < 5:
            examples.append({k: short(row.get(k)) for k in FIELDS})
        if scanned >= limit:
            break
    return {'dataset':DATASET,'scanned':scanned,'created_utc':datetime.now(timezone.utc).isoformat(),
            'field_names':sorted(rows.column_names) if hasattr(rows,'column_names') else sorted(row.keys()) if scanned else [],
            'counts':{k:dict(v.most_common(30)) for k,v in stats.items()},'examples':examples,
            'note':'Examples contain schema summaries, not player names, hand actions, or complete histories. No stakes assumption is made.'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit',type=int,default=2000)
    parser.add_argument('--out',default='build/helena_2009_diagnostic.json')
    args = parser.parse_args()
    if not 1 <= args.limit <= 10000:
        parser.error('--limit must be between 1 and 10000')
    from datasets import load_dataset
    ds = load_dataset(DATASET, split='train', streaming=True)
    result = inspect(ds, args.limit)
    output = Path(args.out)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2,default=str),encoding='utf-8')
    print('Diagnostic complete. Scanned:',result['scanned'],flush=True)
    print('Fields:',result['field_names'],flush=True)
    print('First rejection reasons:',json.dumps(result['counts']['first_failure'],indent=2),flush=True)
    print('Variants:',json.dumps(result['counts']['variant'],indent=2),flush=True)
    print('Source filenames:',json.dumps(result['counts']['source_file'],indent=2),flush=True)
    print('Player counts:',json.dumps(result['counts']['player_count'],indent=2),flush=True)
    print('Report:',output,flush=True)

if __name__ == '__main__':
    main()
