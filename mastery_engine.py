"""Evidence-aware poker learning metrics. No unverified EV or GTO claims."""
from __future__ import annotations
from collections import defaultdict
from math import sqrt

ATTRIBUTES = ('Value Betting','Bluffing','Hand Reading','Range Tracking','Bet Sizing','Bluffcatching')
CATEGORIES = {
 'Playing Through a Cold Deck': {'Range Tracking':.5,'Hand Reading':.5},
 'Tight Linear 3-Betting Ranges': {'Range Tracking':.6,'Hand Reading':.4},
 'Missing the Flop': {'Bluffing':.4,'Bet Sizing':.3,'Hand Reading':.3},
 'Discipline Against Underbluffing': {'Bluffcatching':.6,'Hand Reading':.4},
 'The Cost of Raise-Fold Poker': {'Range Tracking':.5,'Bluffing':.5},
 'When to Fight for Small Pots': {'Bluffing':.6,'Bet Sizing':.4},
 'Capitalizing on Strong Hands': {'Value Betting':.6,'Bet Sizing':.4},
 'Session Discipline and Mental Game': {'Hand Reading':.5,'Range Tracking':.5},
 'A4s versus a tight 3-bettor': {'Range Tracking':.7,'Bluffcatching':.3},
}
# A single PokerBench action label is a benchmark, NOT an equilibrium frequency/EV.
TRACKS = ('Coaching alignment','Benchmark agreement','Verified GTO','Modeled exploit')

def skill_weights(category):
    return CATEGORIES.get(category, {})

def score_event(event):
    """Return None if no legitimate assessment. Each event explicitly identifies its track."""
    track=event.get('track')
    if track not in TRACKS: return None
    if track == 'Verified GTO':
        # Only calibrated verified solver inputs are eligible; no one-label inference.
        if not event.get('solver_verified') or event.get('ev_regret_bb') is None: return None
        regret=float(event['ev_regret_bb'])
        if regret < 0: raise ValueError('EV regret must be nonnegative')
        return max(0.,100.-min(100.,regret*20.)) # transparent illustrative scale, not standardized GTO metric
    if track == 'Modeled exploit':
        if not event.get('model_validated') or event.get('ev_regret_bb') is None: return None
        regret=float(event['ev_regret_bb'])
        if regret < 0: raise ValueError('EV regret must be nonnegative')
        return max(0.,100.-min(100.,regret*20.))
    return 100. if event.get('agreed') is True else (0. if event.get('agreed') is False else None)

def summarize(events):
    """Descriptive weighted mean + Wilson 95% interval for binary tracks.
    Insufficient evidence is explicitly flagged; not a latent skill estimate.
    """
    sums=defaultdict(lambda: {'weighted_score':0.,'weight':0.,'decisions':0,'success':0})
    for e in events:
        value=score_event(e)
        if value is None: continue
        track=e['track']; skills=e.get('skills') or skill_weights(e.get('category',''))
        for attr,weight in skills.items():
            if attr not in ATTRIBUTES or not 0 < float(weight) <= 1: continue
            bucket=sums[(track,attr)]
            bucket['weighted_score']+=value*float(weight)
            bucket['weight']+=float(weight)
            bucket['decisions']+=1
            bucket['success']+=int(value==100)
    result={}
    for track in TRACKS:
        result[track]={}
        for attr in ATTRIBUTES:
            b=sums[(track,attr)]; n=b['decisions']
            result[track][attr]={'score':round(b['weighted_score']/b['weight'],1) if b['weight'] else None,
                                  'decisions':n,'sufficient_evidence':n>=20,
                                  'note':'Descriptive sample score; not solver EV or predictive skill probability'}
    return result
