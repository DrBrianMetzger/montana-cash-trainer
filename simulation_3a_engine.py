"""Milestone 3A cash-hand engine. All amounts are integer dollars for $1/$2.
Assumption-based opponent decisions; no calibrated EV claims. No rake deduction until
house rake is configured. The $800 cap is gross across all pots.
"""
from dataclasses import dataclass, field
from itertools import combinations
from collections import Counter
import random
from helena_rules import decide_helena_rule, decide_helena_h03, DEFAULT_ASSUMPTIONS

CAP=800
RANKS='23456789TJQKA'
SUITS='shdc'

def evaluate_five(cs):
    vs=sorted((RANKS.index(c[0])+2 for c in cs),reverse=True)
    cnt=Counter(vs); flush=len({c[1] for c in cs})==1
    u=set(vs)
    if 14 in u:u.add(1)
    straight=max((h for h in range(5,15) if set(range(h-4,h+1)).issubset(u)),default=0)
    if flush and straight:return (8,straight)
    groups=sorted(((n,v) for v,n in cnt.items()),reverse=True)
    if groups[0][0]==4:return (7,groups[0][1],groups[1][1])
    if groups[0][0]==3 and groups[1][0]>=2:return (6,groups[0][1],groups[1][1])
    if flush:return (5,*vs)
    if straight:return (4,straight)
    if groups[0][0]==3:return (3,groups[0][1],*sorted((v for v in vs if v!=groups[0][1]),reverse=True))
    pairs=sorted((v for v,n in cnt.items() if n==2),reverse=True)
    if len(pairs)>1:return (2,*pairs[:2],max(v for v in vs if v not in pairs[:2]))
    if pairs:return (1,pairs[0],*sorted((v for v in vs if v!=pairs[0]),reverse=True))
    return (0,*vs)

def evaluate(cs):return max(evaluate_five(c) for c in combinations(cs,5))

@dataclass
class Player:
    name:str
    stack:int
    profile:str='baseline'
    hole:list=field(default_factory=list)
    total:int=0
    street_paid:int=0
    folded:bool=False
    acted:bool=False
    vpip:bool=False
    pfr:bool=False
    dealt:bool=False

class Game:
    def __init__(self,stacks=None,seed=None):
        stacks=stacks or [200,50,80,100,120,200,200,400]
        if not 4<=len(stacks)<=9:raise ValueError('4–9 players')
        self.rng=random.Random(seed)
        profiles=['hero','short','loose','loose','passive','baseline','tight','aggressive','baseline']
        self.players=[Player('YOU' if i==0 else f'Helena {i}',int(v),profiles[i]) for i,v in enumerate(stacks)]
        self.button=-1;self.hand_no=0;self.completed=[];self.log=[];self.rake=0
        self.helena_assumptions=DEFAULT_ASSUMPTIONS;self.bot_rule_events=[]
        self.new_hand()

    def new_hand(self):
        if self.hand_no and not self.finished:raise ValueError('Finish the current hand first')
        self.hand_no+=1;self.button=(self.button+1)%len(self.players)
        self.deck=[r+s for r in RANKS for s in SUITS];self.rng.shuffle(self.deck)
        self.board=[];self.street='Preflop';self.finished=False;self.winnings={};self.log=[];self.bot_rule_events=[]
        self.current_bet=2;self.last_full_raise=2;self.pot=0
        for p in self.players:
            p.hole=[self.deck.pop(),self.deck.pop()] if p.stack else []
            p.total=p.street_paid=0;p.folded=not bool(p.stack);p.acted=False;p.vpip=p.pfr=False;p.dealt=bool(p.stack)
        n=len(self.players)
        self.sb=(self.button+1)%n;self.bb=(self.button+2)%n
        self._pay(self.sb,1);self._pay(self.bb,2)
        self.log.append(f'Hand {self.hand_no}: button {self.players[self.button].name}; blinds $1/$2')
        self.turn=(self.bb+1)%n
        self._advance_to_actor()

    def _pay(self,i,amt):
        p=self.players[i];amt=max(0,min(int(amt),p.stack,CAP-self.pot))
        p.stack-=amt;p.total+=amt;p.street_paid+=amt;self.pot+=amt
        return amt

    def live(self):return [i for i,p in enumerate(self.players) if p.dealt and not p.folded]
    def able(self,i):return i in self.live() and self.players[i].stack>0
    def due(self,i):return max(0,self.current_bet-self.players[i].street_paid)
    def remaining(self):return CAP-self.pot

    def effective_call(self,i):
        """Call is capped by available matching room, with short stacks handled separately.
        A prior oversized unmatched bet is normalized on round closure.
        """
        return min(self.due(i),self.players[i].stack,self.remaining())

    def max_target(self,i):
        """Conservative equal-share cap for new aggression, not a dealer-certified ruling.
        Reserve matching room for opponents able to call; all-in short stacks need
        only their available chips. The remainder may become a side pot.
        """
        p=self.players[i]; opponents=[self.players[j] for j in self.live() if j!=i and self.players[j].stack>0]
        if not opponents:return p.street_paid
        # Upper bound of an additional matched bet. Binary search with gross cap.
        lo=0;hi=min(p.stack,self.remaining())
        while lo<hi:
            mid=(lo+hi+1)//2
            required=mid+sum(min(q.stack,max(0,p.street_paid+mid-q.street_paid)) for q in opponents)
            if required<=self.remaining():lo=mid
            else:hi=mid-1
        return p.street_paid+lo

    def legal(self,i):
        if self.finished or self.turn!=i or not self.able(i):return []
        acts=['Fold','Call'] if self.due(i) else ['Check']
        if self.max_target(i)>max(self.current_bet,self.players[i].street_paid):acts.append('Raise' if self.current_bet else 'Bet')
        return acts

    def act(self,i,action,target=None):
        if action not in self.legal(i):raise ValueError('Illegal action for current turn')
        p=self.players[i];due=self.due(i)
        if action=='Fold':p.folded=True;self.log.append(f'{p.name} folds')
        elif action=='Check':self.log.append(f'{p.name} checks')
        elif action=='Call':
            paid=self._pay(i,self.effective_call(i));p.vpip |= paid>0 and not (i==self.bb and due==0)
            self.log.append(f'{p.name} calls ${paid}')
        else:
            if target is None:raise ValueError('Raise target required')
            target=int(target)
            ceiling=self.max_target(i)
            if target>ceiling:target=ceiling
            if target<=self.current_bet:raise ValueError('No room to raise')
            # Short all-in below min raise permitted; otherwise require full raise.
            if target<self.current_bet+self.last_full_raise and target!=p.street_paid+p.stack and target!=ceiling:
                raise ValueError('Below minimum raise')
            previous=self.current_bet
            paid=self._pay(i,target-p.street_paid)
            self.current_bet=p.street_paid
            p.vpip=True;p.pfr |= self.street=='Preflop'
            if self.current_bet-previous>=self.last_full_raise:
                self.last_full_raise=self.current_bet-previous
                for j,q in enumerate(self.players):
                    if j!=i and self.able(j):q.acted=False
            self.log.append(f'{p.name} raises to ${self.current_bet} (added ${paid})')
        p.acted=True
        self.turn=(i+1)%len(self.players)
        self._advance_to_actor()

    def _round_done(self):
        return all((not self.able(i)) or (p.acted and p.street_paid>=self.current_bet) for i,p in enumerate(self.players))

    def _return_uncalled(self):
        # Return excess over next-highest contribution, only if one contributor is highest.
        ordered=sorted(((p.street_paid,i) for i,p in enumerate(self.players)),reverse=True)
        if len(ordered)<2:return
        top,i=ordered[0];second=ordered[1][0]
        if top>second:
            refund=top-second;p=self.players[i]
            p.stack+=refund;p.street_paid-=refund;p.total-=refund;self.pot-=refund
            self.log.append(f'Uncalled ${refund} returned to {p.name}')

    def _advance_to_actor(self):
        for _ in range(25):
            if len(self.live())<=1:
                self._return_uncalled();self._settle();return
            if self._round_done() or self.remaining()==0 or sum(self.able(i) for i in self.live())<=1:
                self._return_uncalled()
                if self.street=='River' or self.remaining()==0 or sum(self.able(i) for i in self.live())<=1:
                    self._runout();return
                self._next_street();continue
            for step in range(len(self.players)):
                i=(self.turn+step)%len(self.players)
                if self.able(i) and (not self.players[i].acted or self.due(i)>0):
                    self.turn=i;return
            raise RuntimeError('No valid actor')
        raise RuntimeError('Street advance exceeded safety limit')

    def _next_street(self):
        self.street={'Preflop':'Flop','Flop':'Turn','Turn':'River'}[self.street]
        self.board.extend(self.deck.pop() for _ in range(3 if self.street=='Flop' else 1))
        self.log.append(f'{self.street}: {" ".join(self.board)}')
        for p in self.players:p.street_paid=0;p.acted=False
        self.current_bet=0;self.last_full_raise=2
        self.turn=(self.button+1)%len(self.players)

    def _runout(self):
        while len(self.board)<5:self.board.append(self.deck.pop())
        self.street='Showdown';self._settle()

    def _settle(self):
        self.finished=True
        live=self.live()
        if len(live)>1 and len(self.board)<5:
            while len(self.board)<5:self.board.append(self.deck.pop())
        scores={i:evaluate(self.players[i].hole+self.board) for i in live} if len(live)>1 else {}
        levels=sorted({p.total for p in self.players if p.total})
        previous=0;payout={i:0 for i in range(len(self.players))};self.pots=[]
        for level in levels:
            contributors=[i for i,p in enumerate(self.players) if p.total>=level]
            value=(level-previous)*len(contributors);previous=level
            if not value:continue
            eligible=[i for i in contributors if i in live]
            if not eligible:raise RuntimeError('Invalid side pot: no eligible player')
            winners=eligible if len(eligible)==1 else [i for i in eligible if scores[i]==max(scores[j] for j in eligible)]
            share,odd=divmod(value,len(winners))
            for i in winners:payout[i]+=share
            for i in sorted(winners)[:odd]:payout[i]+=1
            self.pots.append({'amount':value,'eligible':eligible,'winners':winners})
        if sum(payout.values())!=self.pot:raise RuntimeError('Pot settlement imbalance')
        for i,v in payout.items():self.players[i].stack+=v
        self.winnings=payout
        self.log.append('Settlement: '+', '.join(f'{self.players[i].name} +${v}' for i,v in payout.items() if v))
        self.completed.append({'hand':self.hand_no,'hero_vpip':self.players[0].vpip,'hero_pfr':self.players[0].pfr,
                               'hero_dealt':self.players[0].dealt,'hero_won':payout[0],
                               'hero_contributed':self.players[0].total,'gross_pot':self.pot,
                               'board':list(self.board),'pots':list(self.pots),'actions':list(self.log),
                               'bot_rule_events':list(self.bot_rule_events),
                               'bot_assumptions':{'H01':0.75,'H01_max_pot_fraction':0.75,'H02':0.75,'H03_check':0.90,'H03_fold':0.90,'source':'provisional assumptions; not measured'}})

    def bot_step(self):
        i=self.turn
        if i==0 or self.finished:return
        p=self.players[i];due=self.due(i)
        # Illustrative opponent policy, NOT empirically estimated Helena frequencies.
        ranks=sorted((RANKS.index(c[0])+2 for c in p.hole),reverse=True)
        strength=(ranks[0]+ranks[1])/2+(12 if ranks[0]==ranks[1] else 0)+(2 if p.hole[0][1]==p.hole[1][1] else 0)
        if self.street!='Preflop' and len(self.board)>=3:
            board_ranks=[c[0] for c in self.board]
            strength+=10 if any(c[0] in board_ranks for c in p.hole) else 0
        threshold={'short':9,'loose':8,'passive':9,'baseline':11,'tight':15,'aggressive':10}.get(p.profile,11)
        h03_action, h03_id = decide_helena_h03(
            p.hole, self.board, self.street, due, self.rng, self.helena_assumptions)
        if h03_id:
            if h03_action == 'Bluff':
                ceiling = self.max_target(i)
                minimum = max(self.current_bet + self.last_full_raise, p.street_paid + 2)
                if 'Bet' in self.legal(i) and ceiling >= minimum:
                    target = min(ceiling, max(minimum, self.pot // 3))
                    self.bot_rule_events.append({'hand':self.hand_no,'player':p.name,
                        'street':self.street,'rule':'H03','to_call':due,
                        'pot_before_call':self.pot,'action':'Bet','target':target})
                    self.act(i,'Bet',target)
                    return
                h03_action = 'Check'
            self.bot_rule_events.append({'hand':self.hand_no,'player':p.name,
                'street':self.street,'rule':'H03','to_call':due,
                'pot_before_call':self.pot,'action':h03_action})
            self.act(i,h03_action)
            return
        if due:
            rule_action, rule_id = decide_helena_rule(
                p.hole, self.board, self.street, due, self.pot,
                self.rng, self.helena_assumptions)
            if rule_id:
                self.bot_rule_events.append({'hand':self.hand_no,'player':p.name,
                    'street':self.street,'rule':rule_id,'to_call':due,
                    'pot_before_call':self.pot,'action':rule_action or 'fallback'})
            action = rule_action or ('Call' if strength>=threshold or
                (p.profile=='loose' and self.rng.random()<.35) else 'Fold')
        else:action='Check'
        if action not in self.legal(i):action=self.legal(i)[0]
        self.act(i,action)

    def auto_to_hero(self):
        for _ in range(500):
            if self.finished or self.turn==0:return
            self.bot_step()
        raise RuntimeError('Bot actions exceeded safety limit')
