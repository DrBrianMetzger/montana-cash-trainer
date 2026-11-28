"""Stream and normalize a reproducible 100k-hand exploratory 2009 NLHE sample.

Source: takara-ai/poker_hands (Parquet mirror of UofT PHH dataset).
Run: python import_2009_hands.py --target 100000 --seed 20261128
The sample is NOT a random sample of the entire corpus; see manifest.
"""
import argparse
import gzip
import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

DATASET = 'takara-ai/poker_hands'

def norm(row, seed):
    variant = str(row.get('variant') or '').lower()
    if 'no-limit' not in variant and 'no limit' not in variant and 'nlh' not in variant:
        return None, 'not_nlhe'
    if 'hold' not in variant and 'nlh' not in variant:
        return None, 'not_holdem'
    year = row.get('year')
    if year is not None and int(year) != 2009:
        return None, 'not_2009'
    players = row.get('players') or []
    seats = row.get('seats') or []
    try:
        count = int(row.get('seat_count') or len(players))
    except (ValueError, TypeError):
        return None, 'invalid_seats'
    # seat_count can mean table capacity rather than seated participants.
    active = len(players)
    if not 6 <= active <= 9:
        return None, 'not_6_to_9_players'
    if count < active:
        return None, 'inconsistent_seats'
    try:
        blinds = [float(x or 0) for x in (row.get('blinds_or_straddles') or [])]
    except (ValueError, TypeError):
        return None, 'invalid_blinds'
    positive = sorted(x for x in blinds if x > 0)
    if not positive:
        return None, 'missing_blinds'
    # Avoid incorrectly treating a straddle as the big blind; identify standard
    # blind using the two smallest DISTINCT positive posted amounts.
    distinct = sorted(set(positive))
    bb = distinct[1] if len(distinct) >= 2 else distinct[0]
    if bb <= 0:
        return None, 'invalid_bb'
    # 25NL and 50NL are the primary low-stakes online analogues.
    # Use source_file label where possible, since currency and site conventions vary.
    src = str(row.get('source_file') or '')
    label = src.upper().replace('-', '').replace('_', '')
    if not any(x in label for x in ('25NLH', '50NLH', '25NL', '50NL')):
        return None, 'not_25nl_50nl'
    actions = row.get('actions') or []
    if not actions:
        return None, 'no_actions'
    stacks = row.get('starting_stacks') or []
    cards = row.get('actions') or []
    identity = '|'.join([src, str(row.get('hand') or ''), str(row.get('hand_number_in_file') or ''), str(row.get('time') or '')])
    uid = hashlib.sha256(identity.encode()).hexdigest()[:24]
    def scrub(v):
        if isinstance(v, dict):
            return {str(k): scrub(x) for k,x in v.items()}
        if isinstance(v, (list,tuple)):
            return [scrub(x) for x in v]
        if isinstance(v, (int,float,bool)) or v is None:
            return v
        return str(v)
    # Players anonymized again locally; preserve seat index and action index.
    aliases = [hashlib.sha256((str(seed)+'|'+str(p)).encode()).hexdigest()[:12] for p in players]
    result = {
        'id': uid, 'source': 'uoftcprg_phh_2009_via_takara_ai',
        'source_file': src, 'hand': str(row.get('hand') or ''),
        'venue': str(row.get('venue') or ''), 'year': row.get('year'),
        'variant': str(row.get('variant') or ''), 'table': str(row.get('table') or ''),
        'seat_count': count, 'players_dealt': active,
        'seats': scrub(seats), 'players_hash': aliases,
        'blinds_or_straddles': scrub(blinds), 'big_blind_estimate': bb,
        'starting_stacks': scrub(stacks), 'actions': scrub(actions),
        'action_count': len(actions), 'winnings': scrub(row.get('winnings') or []),
        'known_cards_only': True,
    }
    return result, None

def build(rows, out, target=100000, seed=20261128, max_scanned=5000000):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    seen = set()
    written = scanned = 0
    with gzip.open(out, 'wt', encoding='utf8') as f:
        for row in rows:
            scanned += 1
            obj, reason = norm(row, seed)
            if reason:
                counts[reason] += 1
            elif obj['id'] in seen:
                counts['duplicate'] += 1
            else:
                seen.add(obj['id'])
                f.write(json.dumps(obj, separators=(',', ':'), ensure_ascii=False)+'\n')
                written += 1
                counts['accepted'] += 1
                counts['players_'+str(obj['players_dealt'])] += 1
                counts['venue_'+obj['venue']] += 1
            if written >= target or scanned >= max_scanned:
                break
    manifest = {
        'source_dataset': DATASET,
        'source_original': 'https://zenodo.org/records/13997158',
        'source_mirror': 'https://huggingface.co/datasets/takara-ai/poker_hands',
        'sample_method': 'seeded streaming shuffle buffer then first matching records; NOT globally uniform or representative',
        'seed': seed, 'shuffle_buffer': 10000, 'target': target,
        'scanned': scanned, 'accepted': written, 'max_scanned': max_scanned,
        'filters': {'variant':'NLHE', 'players_dealt':'6-9', 'source_file_stakes':'25NLH or 50NLH'},
        'caveats': ['Online poker from 2009; not live Montana population', 'Big blind inferred from postings; verify before simulation', 'Original actions preserved, not validated for replay', 'Unknown hole cards remain unknown', 'Player pseudonyms are hashes, not true identities'],
        'counts': dict(counts),
        'completed': written == target,
        'created_utc': datetime.now(timezone.utc).isoformat(),
    }
    path = out.with_name('helena_2009_manifest.json')
    path.write_text(json.dumps(manifest, indent=2), encoding='utf8')
    return manifest

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--target', type=int, default=100000)
    ap.add_argument('--seed', type=int, default=20261128)
    ap.add_argument('--max-scanned', type=int, default=5000000)
    ap.add_argument('--out', default='build/helena_2009_100k.jsonl.gz')
    args = ap.parse_args()
    from datasets import load_dataset
    ds = load_dataset(DATASET, split='train', streaming=True)
    ds = ds.shuffle(seed=args.seed, buffer_size=10000)
    result = build(ds, args.out, args.target, args.seed, args.max_scanned)
    print(json.dumps(result, indent=2))
    if not result['completed']:
        raise SystemExit('Target not reached; inspect manifest and consider source format / max-scanned.')

if __name__ == '__main__':
    main()
