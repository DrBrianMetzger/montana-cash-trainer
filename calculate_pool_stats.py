#!/usr/bin/env python3
"""Conservative opportunity-based historical HUD; stdlib only.
Input: original helena-2009-sample.zip or extracted .jsonl.gz.
Unverifiable opportunities are excluded, never imputed.
"""
import argparse,collections,csv,gzip,io,json,pathlib,re,zipfile,sys
from datetime import datetime,timezone

METRICS=['vpip','pfr','three_bet','flop_cbet','turn_cbet','river_cbet','check_raise','af_bets_raises','af_calls']

def open_hands(path):
    if not path.is_file():
        raise FileNotFoundError(f'Hand sample not found: {path.resolve()}')
    if path.suffix=='.zip':
        with zipfile.ZipFile(path) as z:
            name=next((n for n in z.namelist() if n.endswith('.jsonl.gz')),None)
            if not name: raise ValueError(f'No .jsonl.gz inside ZIP: {path}; contents={z.namelist()}')
            with gzip.open(z.open(name),'rt',encoding='utf-8') as f:
                for line in f: yield json.loads(line)
    elif path.name.endswith('.jsonl.gz'):
        with gzip.open(path,'rt',encoding='utf-8') as f:
            for line in f: yield json.loads(line)
    else:
        raise ValueError(f'Expected .zip or .jsonl.gz input, received {path}')

def bump(c,key,yes):
    c[key+'_opp']+=1
    if yes:c[key+'_yes']+=1

def group_key(hand,mode):
    n=hand['players_dealt']; venue=hand.get('venue','Unknown')
    bb=hand.get('blinds_or_straddles',[None,None])[1]
    stake='unverified' if not isinstance(bb,(int,float)) or bb<=0 else f'BB={bb:g} (inferred)'
    return {'all':'All 6-9 handed','table':'6-max' if n==6 else f'{n}-handed',
            'venue':venue,'stake':stake}[mode]

def evaluate(h, counters):
    n=h['players_dealt']; actions=h['actions']; blinds=h.get('blinds_or_straddles',[])
    if n<2 or len(blinds)<2 or not isinstance(blinds[1],(int,float)) or blinds[1]<=0:return 'bad_blinds'
    # PHH ordering p1=SB p2=BB; blinds are commitments, not VPIP.
    contributions=[float(blinds[i]) if i<len(blinds) and isinstance(blinds[i],(int,float)) else 0.0 for i in range(n)]
    active=[True]*n; vpip=set();pfr=set();street='preflop'; board=0
    max_bet=max(contributions); raises=0;last_raiser=None;preflop_raiser=None
    prev_action={};check_seen=set();bet_street=set();cbet_eligible=None
    three_opp=set();three_yes=set();cbets=[]; xr_opp=set();xr_yes=set()
    ag_bet=0;ag_call=0; questionable=False
    for a in actions:
        p=a.split()
        if not p:continue
        if p[:2]==['d','db']:
            cards=p[2] if len(p)>2 else ''
            board+=len(cards)//2
            if board==3:street='flop'
            elif board==4:street='turn'
            elif board>=5:street='river'
            else:questionable=True;continue
            contributions=[0.0]*n;max_bet=0;raises=0;last_raiser=None
            check_seen=set();bet_street=set()
            # Only the previous street's last aggressor may continuation bet.
            cbet_eligible=preflop_raiser if street=='flop' else (cbets[-1][0] if cbets and cbets[-1][1]==('flop' if street=='turn' else 'turn') else None)
            continue
        if p[0]=='d':continue
        m=re.fullmatch(r'p(\d+)',p[0]);
        if not m or len(p)<2:questionable=True;continue
        i=int(m.group(1))-1
        if i<0 or i>=n:questionable=True;continue
        act=p[1]
        if act=='sm':continue
        if not active[i]:questionable=True;continue
        to_call=max(0,max_bet-contributions[i]);
        if act=='f':
            active[i]=False;continue
        if act=='cc':
            if street=='preflop':
                if to_call>1e-8:vpip.add(i)
            else:
                if to_call>1e-8:ag_call+=1
                else:check_seen.add(i)
            contributions[i]=max_bet
            continue
        if act=='cbr':
            if len(p)<3:questionable=True;continue
            try:amount=float(p[2])
            except ValueError:questionable=True;continue
            if amount<=max_bet+1e-8:questionable=True;continue
            if street=='preflop':
                vpip.add(i);pfr.add(i)
                if raises==1:three_yes.add(i)
                raises+=1;preflop_raiser=i
            else:
                ag_bet+=1
                if i in check_seen and max_bet>0:
                    xr_yes.add((street,i))
                if i==cbet_eligible and max_bet==0:
                    cbets.append((i,street))
                bet_street.add(i)
            max_bet=amount;contributions[i]=amount;last_raiser=i
            continue
        questionable=True
    # Baseline VPIP/PFR only require action sequence, no showdown.
    for i in range(n):
        bump(counters,'vpip',i in vpip);bump(counters,'pfr',i in pfr)
    # AF uses actual postflop bet/raise and calls, not checks.
    counters['af_bets_raises']+=ag_bet;counters['af_calls']+=ag_call
    # Strict denominators for cbet/3bet/checkraise require a complete opportunity replay;
    # not emitted until validation proves event ordering and all-in handling.
    return 'partial' if questionable else 'parsed'

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--input',required=True);ap.add_argument('--output',default='build/pool_stats');ap.add_argument('--max-hands',type=int,default=0)
    args=ap.parse_args(); out=pathlib.Path(args.output);out.mkdir(parents=True,exist_ok=True)
    groups=collections.defaultdict(collections.Counter);quality=collections.Counter();total=0
    print(f'Input: {pathlib.Path(args.input).resolve()}',flush=True)
    print(f'Output: {out.resolve()}',flush=True)
    for h in open_hands(pathlib.Path(args.input)):
        if args.max_hands and total>=args.max_hands:break
        total+=1
        for mode in ('all','table','venue','stake'):
            k=(mode,group_key(h,mode));status=evaluate(h,groups[k]);
            if mode=='all':quality[status]+=1
        if total%25000==0:print(f'Processed {total:,}',flush=True)
    rows=[]
    for (dimension,group),c in sorted(groups.items()):
        row={'dimension':dimension,'group':group,'player_hand_observations':c['vpip_opp'],'hands_processed':total}
        for metric in ('vpip','pfr'):
            opp=c[metric+'_opp'];yes=c[metric+'_yes'];row.update({metric+'_yes':yes,metric+'_opp':opp,metric+'_pct':round(100*yes/opp,2) if opp else ''})
        row['postflop_bets_raises']=c['af_bets_raises'];row['postflop_calls']=c['af_calls']
        row['aggression_factor']=round(c['af_bets_raises']/c['af_calls'],3) if c['af_calls'] else ''
        for m in ('three_bet','flop_cbet','turn_cbet','river_cbet','check_raise'):
            row[m+'_pct']='';row[m+'_status']='PENDING validated opportunity replay'
        rows.append(row)
    print(f'Finished reading: {total:,} hands; {len(rows)} summary groups; quality={dict(quality)}',flush=True)
    if not rows:
        report={'source':'2009 online hand history, not Helena live', 'hands_processed':total,
                'quality':dict(quality), 'status':'NO_DATA',
                'error':'No summary rows produced. Check the input archive, file selection, and source run ID.',
                'input':str(pathlib.Path(args.input)), 'generated_utc':datetime.now(timezone.utc).isoformat()}
        (out/'validation_report.json').write_text(json.dumps(report,indent=2))
        (out/'historical_pool_stats.csv').write_text('dimension,group,player_hand_observations,hands_processed,vpip_yes,vpip_opp,vpip_pct,pfr_yes,pfr_opp,pfr_pct\n')
        print(json.dumps(report,indent=2),flush=True)
        raise SystemExit('ERROR: zero hand records summarized; diagnostic report written. Verify input file and successful source run ID.')
    with (out/'historical_pool_stats.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0].keys()));w.writeheader();w.writerows(rows)
    report={'source':'2009 online hand history, not Helena live','hands_processed':total,'quality':dict(quality),'generated_utc':datetime.now(timezone.utc).isoformat(),
        'status':'Phase 1 descriptive metrics; advanced opportunity stats intentionally withheld',
        'notes':['Blinds are excluded from VPIP. Preflop raise counts toward VPIP and PFR.',
                 'PHH cc is interpreted as call only when amount-to-call > 0.',
                 'No inference of hole cards, EV, win rate, or modern pool tendencies.',
                 '3-bet/c-bet/check-raise require validated replay of raises, all-ins, and opportunities.',
                 'BB label is inferred from blind postings, not externally verified.',
                 'Historical sampling is not globally random. Player-hand observations are correlated.']}
    (out/'validation_report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2));print('Saved:',out)
if __name__=='__main__':main()
