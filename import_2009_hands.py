"""Validated 2009 NL Texas Hold'em sample from takara-ai/poker_hands.

No claim of 25NL/50NL or representative live play is made unless stakes can be
verified separately. Source years, game variants and exclusions are enforced.
"""
import argparse
import gzip
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

DATASET = 'takara-ai/poker_hands'
EXCLUDE = ('pluribus/', 'pokerstars-ai', 'acpc/', 'deepstack/', 'libratus/')

def safe(value):
    if isinstance(value, dict):
        return {str(k): safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)

def eligible(row):
    src = str(row.get('source_file') or '')
    source = src.lower().replace('\\', '/')
    if any(x in source for x in EXCLUDE):
        return None, 'excluded_experiment'
    try:
        year = int(row.get('year'))
    except (TypeError, ValueError):
        return None, 'missing_or_invalid_year'
    if year != 2009:
        return None, 'not_2009'
    # PHH variant code NT means no-limit Texas Hold'em.
    variant = str(row.get('variant') or '').strip().lower()
    if variant not in ('nt', 'nlhe', 'nlh', 'no-limit texas hold’em', "no-limit texas hold'em", 'no limit texas holdem', 'no-limit hold’em', "no-limit hold'em"):
        return None, 'not_nlhe'
    players = row.get('players')
    if not isinstance(players, (list, tuple)) or not 6 <= len(players) <= 9:
        return None, 'not_6_to_9_players'
    actions = row.get('actions')
    if not isinstance(actions, (list, tuple)) or not actions:
        return None, 'no_actions'
    postings = row.get('blinds_or_straddles')
    if not isinstance(postings, (list, tuple)) or not postings:
        return None, 'missing_blinds'
    try:
        amounts = [float(x or 0) for x in postings]
    except (ValueError, TypeError):
        return None, 'invalid_blinds'
    if not any(x > 0 for x in amounts):
        return None, 'missing_positive_blinds'
    # Do not infer a precise BB from a posting list containing straddles/antes.
    # For HUD calculations, the original posting vector remains authoritative.
    try:
        seats = int(row.get('seat_count') or len(players))
    except (TypeError, ValueError):
        return None, 'invalid_seat_count'
    if seats < len(players):
        return None, 'inconsistent_seat_count'
    identity = '|'.join((src, str(row.get('hand_number_in_file') or ''), str(row.get('hand') or ''), str(row.get('year'))))
    uid = hashlib.sha256(identity.encode('utf-8')).hexdigest()[:24]
    return {
        'id': uid,
        'source': 'takara-ai/poker_hands (PHH mirror)',
        'source_file': src,
        'year': year,
        'variant': row.get('variant'),
        'venue': row.get('venue'),
        'players_dealt': len(players),
        'seat_count': seats,
        'seats': safe(row.get('seats')),
        'players_hash': [hashlib.sha256(('helena2009|'+str(p)).encode()).hexdigest()[:16] for p in players],
        'blinds_or_straddles': safe(postings),
        'starting_stacks': safe(row.get('starting_stacks')),
        'actions': safe(actions),
        'winnings': safe(row.get('winnings')),
        'stakes_verified': False,
        'hole_cards_complete': False,
        'replay_validated': False,
    }, None

def build(rows, args):
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    manifest_path = out.with_name('helena_2009_manifest.json')
    counts = Counter()
    sources = Counter()
    scanned = accepted = 0
    seen = set()
    # The preflight checks the *same* stream and avoids another 5m scan
    # if the source does not contain a useful fraction of eligible hands.
    preflight_pass = 0
    halted = None
    with gzip.open(out, 'wt', encoding='utf-8') as f:
        for row in rows:
            scanned += 1
            obj, reason = eligible(row)
            if reason:
                counts[reason] += 1
            elif obj['id'] in seen:
                counts['duplicate'] += 1
            else:
                seen.add(obj['id'])
                accepted += 1
                sources[obj['source_file']] += 1
                f.write(json.dumps(obj, separators=(',', ':'), ensure_ascii=False)+'\n')
                if scanned <= args.preflight:
                    preflight_pass += 1
            if scanned % 10000 == 0:
                print(f'Progress: scanned={scanned:,} accepted={accepted:,}', flush=True)
            if scanned == args.preflight and preflight_pass < args.min_preflight_matches:
                halted = 'preflight_insufficient_matches'
                print(f'Preflight stopped: {preflight_pass} eligible in {scanned} rows. Source may be ordered or sparse.', flush=True)
                break
            if accepted >= args.target or scanned >= args.max_scanned:
                break
    manifest = {
        'dataset': DATASET, 'target': args.target, 'scanned': scanned,
        'accepted': accepted, 'max_scanned': args.max_scanned,
        'preflight': args.preflight, 'min_preflight_matches': args.min_preflight_matches,
        'halted_reason': halted, 'completed': accepted >= args.target,
        'filters': {'year': 2009, 'variant': 'NT/no-limit Texas Holdem', 'players': '6-9', 'stakes': 'not verified', 'excluded_sources': list(EXCLUDE)},
        'rejections': dict(counts),
        'source_files_top_30': dict(sources.most_common(30)),
        'caveats': ['Dataset is not a representative live Helena pool', 'Online stakes not verified; do not label 25NL/50NL', 'Actions not yet replay-validated', 'Player names hashed', 'Sample is streaming-order dependent, not globally random'],
        'created_utc': datetime.now(timezone.utc).isoformat(),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(json.dumps(manifest, indent=2), flush=True)
    return manifest

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--target', type=int, default=100000)
    ap.add_argument('--seed', type=int, default=20261128)
    ap.add_argument('--max-scanned', type=int, default=5000000)
    ap.add_argument('--preflight', type=int, default=50000)
    ap.add_argument('--min-preflight-matches', type=int, default=1)
    ap.add_argument('--out', default='build/helena_2009_100k.jsonl.gz')
    args = ap.parse_args()
    if not (0 < args.preflight <= args.max_scanned and 0 <= args.min_preflight_matches <= args.preflight):
        ap.error('Invalid preflight settings')
    from datasets import load_dataset
    rows = load_dataset(DATASET, split='train', streaming=True)
    # Do not shuffle: it can obscure ordering and incur remote I/O overhead.
    manifest = build(rows, args)
    if not manifest['completed']:
        raise SystemExit('Target not reached; see uploaded manifest for counts and source distribution.')

if __name__ == '__main__':
    main()
