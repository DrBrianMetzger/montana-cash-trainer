"""Paired preflop isolation *showdown proxy*, not full-hand poker EV.
No turn/river betting; sampled equity is realized at showdown without future decisions.
Cap and rake are explicit; unresolved house-rule cases are excluded.
"""
import random, math
from itertools import combinations
from collections import Counter
from helena_bot import HelenaLimpCaller

RANKS='23456789TJQKA'; SUITS='shdc'
DECK=[r+s for r in RANKS for s in SUITS]
SIZES=(10,14,18)

def rank5(cards):
    vals=sorted((RANKS.index(c[0])+2 for c in cards),reverse=True)
    ct=Counter(vals);groups=sorted(((n,v) for v,n in ct.items()),reverse=True)
    flush=len({c[1] for c in cards})==1
    distinct=set(vals)
    if 14 in distinct:distinct.add(1)
    straight=next((hi for hi in range(14,4,-1) if all(v in distinct for v in range(hi-4,hi+1))),0)
    if flush and straight:return (8,straight)
    if groups[0][0]==4:return (7,groups[0][1],groups[1][1])
    if groups[0][0]==3 and groups[1][0]>=2:return (6,groups[0][1],groups[1][1])
    if flush:return (5,*vals)
    if straight:return (4,straight)
    if groups[0][0]==3:return (3,groups[0][1],*sorted((v for v in vals if v!=groups[0][1]),reverse=True))
    if groups[0][0]==2 and groups[1][0]==2:
        pair=sorted((groups[0][1],groups[1][1]),reverse=True)
        return (2,*pair,max(v for v in vals if v not in pair))
    if groups[0][0]==2:return (1,groups[0][1],*sorted((v for v in vals if v!=groups[0][1]),reverse=True))
    return (0,*vals)

def rank7(cards):return max(map(rank5,combinations(cards,5)))

def trial(seed,profile):
    rng=random.Random(seed)
    deck=DECK[:];rng.shuffle(deck)
    # Fixed hero range: AKo. Condition on the two hero cards being dealt.
    hero=['As','Kh'];remaining=[c for c in deck if c not in hero]
    villain=remaining[:2];board=remaining[2:7]
    a=rank7(hero+board);b=rank7(villain+board)
    outcome=(1 if a>b else -1 if a<b else 0)
    u=random.Random(seed+9999991).random()
    results={}
    for size in SIZES:
        p=profile.call_probability(size);called=u<p
        # 1/2 six-max: SB $1, BB $2, limper $2. Hero raises total $size.
        # On a fold, hero wins $5 dead money less $2 rake (assumption).
        # On a call, gross pot = 2*size + $3 blind dead money.
        gross=2*size+3
        cap_affected=gross>800
        if cap_affected:raise ValueError('Cap-affected spot; house rules unverified')
        rake=2.0 # Assumed fixed 1 BB; real no-flop-no-drop unverified
        net=(gross-rake)/2-size if called and outcome==0 else ((gross-rake-size) if called and outcome==1 else (-size if called else 5-rake))
        results[size]={'net':net,'called':called,'heads_up':called,'gross':gross}
    return results

def run(n=1000,seed=42):
    if n<2:raise ValueError('Need at least two paired opportunities')
    output=[];raw={}
    for variant in ('tighter','baseline','stickier'):
        profile=HelenaLimpCaller(variant)
        data=[trial(seed+i,profile) for i in range(n)]
        raw[variant]=data
        for size in SIZES:
            vals=[x[size]['net'] for x in data];mean=sum(vals)/n
            sd=math.sqrt(sum((v-mean)**2 for v in vals)/(n-1))
            diffs=[x[size]['net']-x[10]['net'] for x in data];dm=sum(diffs)/n
            dsd=math.sqrt(sum((v-dm)**2 for v in diffs)/(n-1))
            output.append({'profile':variant,'raise_to_$':size,'opportunities':n,
                'HU_calls':sum(x[size]['heads_up'] for x in data),
                'HU_%_per_opportunity':100*sum(x[size]['heads_up'] for x in data)/n,
                'net_$_per_opportunity':round(mean,3),
                'net_$_per_100_dealt_hands':'N/A — sampled opportunities only',
                'paired_delta_vs_$10':round(dm,3),
                'paired_delta_95%_low':round(dm-1.96*dsd/math.sqrt(n),3),
                'paired_delta_95%_high':round(dm+1.96*dsd/math.sqrt(n),3)})
    return output
