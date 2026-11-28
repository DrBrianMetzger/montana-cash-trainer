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
        else: unique[f'legacy:{len(unique)}'] = row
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


def confusion_matrix(records):
    """Rows = user's prediction; columns = historical Pluribus action."""
    counts = {guess:{actual:0 for actual in CLASSES} for guess in CLASSES}
    for row in records:
        guess,actual=row.get('guess'),row.get('actual')
        if guess in counts and actual in counts[guess]: counts[guess][actual]+=1
    return counts

def mistake_insight(records):
    if len(records) < 20:
        return f'Only {len(records)} predictions recorded; no directional leak conclusion yet (minimum 20). Review individual decisions.'
    wrong=[r for r in records if r.get('guess')!=r.get('actual')]
    if not wrong: return 'No mismatches recorded yet.'
    aggressive=sum(r.get('guess')=='Bet / raise' and r.get('actual')!='Bet / raise' for r in wrong)
    passive=sum(r.get('guess')!='Bet / raise' and r.get('actual')=='Bet / raise' for r in wrong)
    if aggressive>passive: return 'You have more often predicted aggression when Pluribus was not aggressive.'
    if passive>aggressive: return 'You have more often missed recorded Pluribus aggression.'
    return 'Review the mismatched hands to identify a pattern.'

def coaching_feedback(guess,actual,street,confidence):
    """Evidence-safe coaching: never invents a reason for Pluribus's action."""
    if guess==actual:
        lead=f'You correctly anticipated the recorded {street.lower()} action.'
    elif actual=='Bet / raise':
        lead=f'You underestimated Pluribus aggression on this {street.lower()} decision.'
    elif guess=='Bet / raise':
        lead=f'You expected more aggression than Pluribus showed on this {street.lower()} decision.'
    elif actual=='Fold':
        lead='You expected Pluribus to continue, but it folded.'
    else:
        lead='You expected a fold, but Pluribus continued without a bet or raise.'
    if confidence>=4 and guess!=actual:
        lead+=' You were highly confident; revisit your assumptions about the prior action and ranges.'
    elif confidence<=2 and guess==actual:
        lead+=' You matched the action with low confidence; repeat similar spots to test consistency.'
    return lead+' A single recorded action is not proof of an optimal strategy.'

def recent_agreement(records,window=30):
    """Recent results require chronological input order."""
    rows=list(records)[-window:]
    return summarize(rows)['overall']
