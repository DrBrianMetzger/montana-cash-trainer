"""Pure, auditable Pluribus prediction metrics; no solver or EV claims."""
from collections import defaultdict
from math import sqrt

STREETS = ('Preflop', 'Flop', 'Turn', 'River')
CLASSES = ('Fold', 'Check / call', 'Bet / raise')

def wilson_interval(hits, total, z=1.96):
    if not total: return (None, None)
    p = hits / total
    d = 1 + z*z/total
    center = (p + z*z/(2*total))/d
    margin = z*sqrt((p*(1-p)+z*z/(4*total))/total)/d
    return (round(100*(center-margin),1), round(100*(center+margin),1))

def summarize(records):
    """One row per unique historical decision. Results are prediction agreement."""
    unique = {}
    for row in records:
        key = row.get('hand_key') or row.get('key')
        if key is not None: unique[key] = row
    rows = list(unique.values())
    def stats(items):
        n=len(items); hits=sum(x.get('guess')==x.get('actual') for x in items)
        return {'n':n,'hits':hits,'accuracy':round(100*hits/n,1) if n else None,'ci95':wilson_interval(hits,n)}
    streets={s:stats([r for r in rows if r.get('street')==s]) for s in STREETS}
    actions={a:stats([r for r in rows if r.get('actual')==a]) for a in CLASSES}
    confidence={i:stats([r for r in rows if r.get('confidence')==i]) for i in range(1,6)}
    return {'overall':stats(rows),'by_street':streets,'by_actual_action':actions,'by_confidence':confidence}

def weak_street(metrics, minimum=5):
    eligible=[(v['accuracy'],s) for s,v in metrics['by_street'].items() if v['n']>=minimum]
    return min(eligible)[1] if eligible else None
