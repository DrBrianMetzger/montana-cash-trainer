"""Run on GitHub Actions after checking out the public phh-dataset repository."""
import argparse
import gzip
import json
import tomllib
from collections import Counter
from pathlib import Path
from pluribus_library import index_hand


def build(source, output):
    root = Path(source)
    paths = sorted(root.rglob('*.phh'))
    rows, accepted, errors = [], 0, 0
    for p in paths:
        rel = p.relative_to(root).as_posix()
        # The public source convention is data/pluribus/<folder>/<hand>.phh.
        if not __import__('re').fullmatch(r'\d+/\d+\.phh', rel):
            continue
        try:
            hand = tomllib.loads(p.read_text(encoding='utf-8'))
            indexed = index_hand(hand, rel)
            if indexed:
                rows.extend(indexed)
                accepted += 1
        except (OSError, ValueError, UnicodeError, KeyError, TypeError):
            errors += 1
    if not rows:
        raise RuntimeError(f'No indexable hands at {root}; verify dataset checkout and PHH format')
    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, 'wt', encoding='utf-8', compresslevel=9) as f:
        json.dump(rows, f, separators=(',', ':'))
    print(json.dumps({'source_files': len(paths), 'indexed_hands': accepted,
                      'indexed_decisions': len(rows), 'errors': errors,
                      'positions': dict(Counter(r['position'] for r in rows))}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True)
    parser.add_argument('--output', default='data/pluribus_index.json.gz')
    args = parser.parse_args()
    build(args.source, args.output)
