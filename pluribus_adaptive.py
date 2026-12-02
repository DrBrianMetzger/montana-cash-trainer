"""Transparent, solver-free adaptive selection for recorded Pluribus decisions.

This module measures *prediction agreement*, never EV or GTO skill.
No external dependencies; testable without Streamlit.
"""
from collections import defaultdict
from math import log1p
import random

from poker_positions import canonical_position

POSITION_FIELDS = ('position', 'opponent_position')
FIELDS = ('position', 'street', 'spot', 'opponent_position')


def normalize_record(record):
    """Convert existing v2.6 predictions to a safe adaptive observation."""
    if not isinstance(record, dict) or not record.get('street'):
        return None
    confidence = record.get('confidence', 3)
    try:
        confidence = max(1, min(5, int(confidence)))
    except (ValueError, TypeError):
        confidence = 3
    # Position metadata in Pluribus history comes from the six-max index.
    fields = {key: record.get(key) or '' for key in FIELDS}
    for field in POSITION_FIELDS:
        fields[field] = canonical_position(fields[field], 6)
    return {
        'correct': record.get('guess') == record.get('actual'),
        'confidence': confidence,
        **fields,
    }


def summarize_records(records):
    """One entry per observed decision; category totals include sample sizes."""
    groups = defaultdict(lambda: {'n': 0, 'correct': 0, 'confident_misses': 0})
    for record in records:
        obs = normalize_record(record)
        if obs is None:
            continue
        for field in FIELDS:
            if not obs[field]:
                continue
            key = (field, obs[field])
            g = groups[key]
            g['n'] += 1
            g['correct'] += int(obs['correct'])
            g['confident_misses'] += int(not obs['correct'] and obs['confidence'] >= 4)
    for g in groups.values():
        g['accuracy'] = g['correct'] / g['n']
    return dict(groups)


def priority(row, stats):
    """Bounded priority; unseen groups remain eligible, not automatically weakest.

    Uses a modest Beta(2,2) prior and sample-size shrinkage, so one error
    doesn't dominate a category. High-confidence misses receive a small bonus.
    """
    parts = []
    for field, weight in [('position', 0.22), ('street', 0.28),
                          ('spot', 0.38), ('opponent_position', 0.12)]:
        value = row.get(field)
        if field in POSITION_FIELDS:
            value = canonical_position(value, 6)
        group = stats.get((field, value))
        if not group:
            continue
        n = group['n']
        smoothed_error = (n - group['correct'] + 2) / (n + 4)
        confidence_bonus = min(0.12, 0.04 * group['confident_misses'] / (n + 2))
        # Reduce strength of tiny samples while allowing early learning.
        strength = n / (n + 8)
        parts.append((weight, strength * (smoothed_error - 0.5 + confidence_bonus)))
    adjustment = sum(w * a for w, a in parts)
    return max(0.4, min(2.5, 1.0 + 3.0 * adjustment))


def choose_adaptive(rows, seen, records, rng=None, exploration=0.25):
    """Randomly draw from all eligible rows, weighted by observed weak areas.

    Exploration fraction maintains random practice and prevents overfitting.
    Already seen decisions are avoided until the matching pool is exhausted.
    """
    if not rows:
        return None
    rng = rng or random
    pool = [r for r in rows if r['id'] not in seen] or rows
    if rng.random() < exploration:
        return rng.choice(pool)
    stats = summarize_records(records)
    weights = [priority(r, stats) for r in pool]
    return rng.choices(pool, weights=weights, k=1)[0]


def weakest_categories(records, limit=6):
    stats = summarize_records(records)
    candidates = [(field, value, g) for (field, value), g in stats.items() if g['n'] >= 3]
    return sorted(candidates, key=lambda x: ((x[2]['correct'] + 2)/(x[2]['n']+4), -x[2]['n']))[:limit]
