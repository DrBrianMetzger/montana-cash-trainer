"""Milestone 3A cash-hand engine. All amounts are integer dollars for $1/$2.
Assumption-based opponent decisions; no calibrated EV claims. No rake deduction until
house rake is configured. The $800 cap is gross across all pots.
"""
from dataclasses import dataclass, field
from itertools import combinations
from collections import Counter
import random
from helena_rules import DEFAULT_ASSUMPTIONS
from poker_positions import canonical_position
from helena_bots import PROFILES, DecisionContext, decide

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
    def __init__(self,stacks=None,seed=None,profiles=None):
        stacks=stacks or [200,200,80,100,120,200,150,60]
        if not 4<=len(stacks)<=9:raise ValueError('4–9 players')
        self.rng=random.Random(seed)
        profiles = profiles or ['hero','trevor','iggy','steve','jen17','alex','passive','short','aggressive'][:len(stacks)]
        if len(profiles) != len(stacks) or profiles[0] != 'hero' or any(k not in PROFILES for k in profiles[1:]):
            raise ValueError('Invalid profile lineup')
        if len(set(profiles[1:])) != len(profiles[1:]):
            raise ValueError('Duplicate opponents in lineup')
        self.players=[Player('YOU' if i==0 else PROFILES[profiles[i]].display_name,int(v),profiles[i]) for i,v in enumerate(stacks)]
        self.button=-1;self.hand_no=0;self.completed=[];self.log=[];self.rake=0
        self.helena_assumptions=DEFAULT_ASSUMPTIONS;self.bot_rule_events=[]
        self.trevor_initial_buyin = int(stacks[1]) if len(stacks)>1 else 0
        self.trevor_total_buyins = self.trevor_initial_buyin
        self.trevor_rebuys = 0
        self.trevor_peak_profit = 0
        self.new_hand()

    def trevor_session_summary(self):
        """Session trajectory, not an inferred in-hand strategy or departure probability."""
        if len(self.players)<2 or self.players[1].profile!='trevor':
            return dict(current_profit=0,peak_profit=0,drawdown=0,rebuys=0)
        profit=self.players[1].stack-self.trevor_total_buyins
        return dict(current_profit=profit,peak_profit=self.trevor_peak_profit,
                    drawdown=max(0,self.trevor_peak_profit-profit),rebuys=self.trevor_rebuys)

    def trevor_rebuy(self):
        """Explicitly rebuy after busting; do not fabricate a probability."""
        if not self.finished or len(self.players)<2 or self.players[1].profile!='trevor':
            raise ValueError('Trevor rebuy is only available between completed hands')
        if self.players[1].stack!=0 or self.trevor_rebuys>=1:
            raise ValueError('Trevor may rebuy once after busting')
        self.players[1].stack=200
        self.trevor_total_buyins+=200
        self.trevor_rebuys+=1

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
        if len(self.players)>1 and self.players[1].profile=='trevor':
            self.trevor_peak_profit=max(self.trevor_peak_profit,
                                        self.players[1].stack-self.trevor_total_buyins)
        self.log.append('Settlement: '+', '.join(f'{self.players[i].name} +${v}' for i,v in payout.items() if v))
        self.completed.append({'hand':self.hand_no,'hero_vpip':self.players[0].vpip,'hero_pfr':self.players[0].pfr,
                               'hero_dealt':self.players[0].dealt,'hero_won':payout[0],
                               'hero_contributed':self.players[0].total,'gross_pot':self.pot,
                               'board':list(self.board),'pots':list(self.pots),'actions':list(self.log),
                               'bot_rule_events':list(self.bot_rule_events),
                               'bot_assumptions':{'source':'3C.1 opponent policies are provisional; not measured Helena frequencies'}})

    def _position(self, i):
        if i == self.sb: return 'SB'
        if i == self.bb: return 'BB'
        if i == self.button: return 'BTN'
        order = [(self.bb + k) % len(self.players) for k in range(1, len(self.players)-2)]
        order = [j for j in order if self.players[j].dealt]
        if i not in order: return 'HJ'
        labels = ['UTG','UTG+1','LJ','HJ','CO']
        labels = labels[-len(order):] if len(order) <= len(labels) else ['UTG'] * len(order)
        position = labels[order.index(i)]
        return canonical_position(position, sum(player.dealt for player in self.players))

    def bot_step(self):
        """Call 3C.1 policy; retain 3A as the sole authority for legal actions and chips."""
        i=self.turn
        if i==0 or self.finished:return
        p=self.players[i]
        legal=self.legal(i)
        if not legal:return
        due=self.effective_call(i)
        max_target=self.max_target(i)
        minimum=max(self.current_bet+self.last_full_raise,p.street_paid+1)
        can_aggress=('Raise' in legal or 'Bet' in legal) and max_target>self.current_bet
        ctx=DecisionContext(
            hole=tuple(p.hole),board=tuple(self.board),position=self._position(i),
            pot=self.pot,to_call=due,stack=p.stack,
            effective_stack=min([p.stack]+[q.stack for j,q in enumerate(self.players) if j!=i and j in self.live()]),
            min_raise_to=float(minimum) if can_aggress else None,
            current_street_bet=float(p.street_paid),
            legal_actions=tuple(a.lower() for a in legal),
            opponents=len(self.live())-1,
            preflop_limpers=sum(1 for j,q in enumerate(self.players) if j!=i and q.vpip and not q.pfr) if self.street=='Preflop' else 0,
            pot_cap=CAP)
        decision=decide(PROFILES[p.profile],ctx,self.rng)
        action=decision.action.capitalize()
        target=None
        if action in ('Raise','Bet'):
            proposed=int(round(decision.amount or minimum))
            target=min(max_target,max(minimum,proposed))
            if target<=self.current_bet:
                action='Call' if 'Call' in legal else 'Check'
                target=None
        if action not in legal:
            action='Call' if 'Call' in legal else 'Check' if 'Check' in legal else 'Fold'
            target=None
        self.bot_rule_events.append({'hand':self.hand_no,'player':p.name,
            'street':self.street,'rule':decision.rule,'action':action,
            'target':target,'reason':decision.reason,'assumed_policy':True,
            'to_call':due,'pot_before_action':self.pot})
        self.act(i,action,target)

    def auto_to_hero(self):
        for _ in range(500):
            if self.finished or self.turn==0:return
            self.bot_step()
        raise RuntimeError('Bot actions exceeded safety limit')
