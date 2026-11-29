"""MCT 3C.1: opponent policy. Standard-library only. Amounts in dollars.

Integration contract: caller owns deck, legal actions, pot accounting, $800 cap,
side pots and hand-history persistence. This module only recommends legal actions.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from collections import Counter
import random
from typing import Optional

RANKS = '23456789TJQKA'
SUITS = 'cdhs'


def parse_card(card: str) -> tuple[int, str]:
    if len(card) != 2 or card[0].upper() not in RANKS or card[1].lower() not in SUITS:
        raise ValueError(f'Invalid card: {card!r}; use e.g. Ah, Td, 6c')
    return (RANKS.index(card[0].upper()) + 2, card[1].lower())


def evaluate_five(cards):
    ranks = sorted((c[0] for c in cards), reverse=True)
    counts = Counter(ranks)
    groups = sorted(((n, r) for r, n in counts.items()), reverse=True)
    flush = len({c[1] for c in cards}) == 1
    unique = sorted(set(ranks), reverse=True)
    if 14 in unique: unique.append(1)
    straight = next((unique[i] for i in range(len(unique)-4)
                     if unique[i]-unique[i+4] == 4), 0)
    if flush and straight: return (8, straight)
    if groups[0][0] == 4:
        return (7, groups[0][1], max(r for r in ranks if r != groups[0][1]))
    if groups[0][0] == 3 and groups[1][0] >= 2:
        return (6, groups[0][1], groups[1][1])
    if flush: return (5, *ranks)
    if straight: return (4, straight)
    if groups[0][0] == 3:
        return (3, groups[0][1], *sorted((r for r in ranks if r != groups[0][1]), reverse=True))
    if groups[0][0] == 2 and groups[1][0] == 2:
        hi, lo = sorted((groups[0][1], groups[1][1]), reverse=True)
        return (2, hi, lo, max(r for r in ranks if r not in (hi, lo)))
    if groups[0][0] == 2:
        return (1, groups[0][1], *sorted((r for r in ranks if r != groups[0][1]), reverse=True))
    return (0, *ranks)


def evaluate(cards: list[str]) -> tuple:
    from itertools import combinations
    if not 5 <= len(cards) <= 7: raise ValueError('Evaluate 5–7 cards')
    parsed = [parse_card(c) for c in cards]
    if len(set(parsed)) != len(parsed): raise ValueError('Duplicate cards')
    return max(evaluate_five(c) for c in combinations(parsed, 5))


def hand_features(hole: list[str], board: list[str]) -> dict:
    """Postflop features, including flush/straight draws and pair quality."""
    if len(hole) != 2 or len(board) not in (3, 4, 5): raise ValueError('Need 2 hole cards and 3–5 board cards')
    cards = hole + board
    rank = evaluate(cards)
    h = [parse_card(c) for c in hole]
    b = [parse_card(c) for c in board]
    suits = Counter(c[1] for c in cards)
    flush_draw = len(board) < 5 and max(suits.values()) == 4
    unique = {c[0] for c in cards}
    if 14 in unique: unique.add(1)
    straight_draw = False
    if len(board) < 5 and rank[0] < 4:
        straight_draw = any(len(unique.intersection(set(range(lo,lo+5)))) >= 4 for lo in range(1,11))
    board_max = max(c[0] for c in b)
    top_pair = rank[0] == 1 and any(c[0] == board_max for c in h)
    return dict(category=rank[0], rank=rank, top_pair=top_pair,
                flush_draw=flush_draw, straight_draw=straight_draw,
                strong_draw=flush_draw or straight_draw)


def preflop_tier(hole: list[str]) -> int:
    """Coarse hand grouping, NOT solver ranges. 0 premium, 1 strong, 2 playable, 3 speculative, 4 weak."""
    a,b = [parse_card(c) for c in hole]
    hi,lo = sorted((a[0],b[0]),reverse=True)
    suited = a[1] == b[1]
    if hi == lo:
        return 0 if hi >= 12 else 1 if hi >= 9 else 2 if hi >= 5 else 3
    if hi == 14 and lo == 13: return 0
    if hi == 14 and lo >= 11: return 1
    if hi == 14 and lo >= 9 and suited: return 1
    if hi == 13 and lo >= 11: return 1 if suited else 2
    if hi == 12 and lo == 11: return 2
    if hi == 14 and lo >= 8: return 2 if suited else 3
    if suited and hi >= 10 and hi-lo <= 2: return 2
    if suited and hi-lo <= 2 and hi >= 6: return 3
    return 4


@dataclass(frozen=True)
class BotProfile:
    key: str
    display_name: str
    open_size: float = 12.0
    looseness: float = 0.0       # -1 tight to +1 loose; assumed, not measured
    aggression: float = 0.0      # -1 passive to +1 aggressive
    call_stickiness: float = 0.0 # -1 folds more to +1 calls more
    bluff_rate: float = 0.08     # illustrative policy assumption
    evidence: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()


PROFILES = {
    'trevor': BotProfile('trevor','Trevor',15,0.15,0.25,0.0,0.08,
        ('Observed opens $12–$20 with mixed holdings','Observed speculative limps and strong river value bets'),
        ('Opening range, bluff frequency and aggression weights unmeasured',)),
    'iggy': BotProfile('iggy','Iggy',17,0.10,0.3,0.0,0.06,
        ('Observed $17 AKo open','Observed aggressive bet with top pair and two-pair shove'),
        ('General opening range and aggression frequency unmeasured',)),
    'steve': BotProfile('steve','Steve',12,-0.25,-0.25,0.4,0.03,
        ('Reported conservative preflop and sticky river calls'),
        ('Call and bluff frequencies unmeasured',)),
    'jen17': BotProfile('jen17','Jen17',17,0,0,0,0.08,
        ('Observed $17 opening tendency','Less frequent table appearance'),
        ('Range and all postflop frequencies unknown; neutral defaults',)),
    'alex': BotProfile('alex','Alex Cummings',15,0,0,0,0.08,
        ('Observed MP $15 open with 66',),('Range and frequencies unknown',)),
    'passive': BotProfile('passive','Passive Helena Regular',12,0.35,-0.45,0.35,0.03,
        ('Composite of observed wide limp-calling and passive tendencies',),
        ('Composite policy is not an individual measured player',)),
    'short': BotProfile('short','Short-Stack Recreational',10,0.15,0.15,0.0,0.06,
        ('Observed Helena short stacks around $40–$80',),
        ('Shove range is configurable and not measured',)),
    'david': BotProfile('david','David Dobbins',12,-0.35,-0.30,0.10,0.025,
        ('Tight-passive baseline','Observed short-stack shove with top pair and nut flush draw'),
        ('Shove frequency and preflop range unmeasured',)),
    'sara': BotProfile('sara','Sara Dobbins',12,-0.35,-0.55,0.30,0.015,
        ('Observed AKs limp','Observed turn check with top two pair','Reported river check after missed draw'),
        ('Premium limp frequency and draw-call thresholds assumed',)),
    'diana': BotProfile('diana','Diana McDonald',15,0.20,-0.20,0.65,0.035,
        ('Observed QQ open','Reported AJs preference and $15 opens','Reported limping and flat-calling three-bets'),
        ('Sticky-call frequencies and draw behavior assumed; good-luck remark is not a measured strategy',)),
    'russell': BotProfile('russell','Russell',12,0.05,0.20,0.0,0.07,
        ('Observed $12 open with 77','Reported occasional bluffs and large bets with big hands'),
        ('Bluff and value sizing frequencies assumed',)),
    'noa': BotProfile('noa','Noa',12,0.05,0.45,-0.05,0.15,
        ('Observed KQo open','Reported non-limper, deliberate sizing, bets draws and value'),
        ('GTO-aware approximation, not a solver or measured equilibrium strategy',)),
    'thomas': BotProfile('thomas','Thomas',12,0.25,0.15,0.05,0.06,
        ('Observed SB completion with K7 suited and pot-sized lead on king-high flop'),
        ('Frequency of weak top-pair leads unmeasured',)),
    'kurt': BotProfile('kurt','Kurt',12,-0.05,-0.25,0.25,0.04,
        ('Observed flat-call with AK versus $12 open'),('Premium flat frequency unmeasured',)),
    'shawn': BotProfile('shawn','Shawn',12,-0.15,0.35,0.05,0.035,
        ('Observed TT raise, AA three-bet, and flop shove'),('Flop shove context and frequency unmeasured',)),
    'aggressive': BotProfile('aggressive','Aggressive Helena Regular',15,0.15,0.35,0,0.12,
        (),('Generic simulation-only baseline',)),
    'regular': BotProfile('regular','Live Regular',12,-0.1,0.1,-0.05,0.08,
        (),('Generic baseline; not a measured Helena opponent',)),
}

@dataclass(frozen=True)
class DecisionContext:
    hole: tuple[str,str]
    board: tuple[str,...] = ()
    position: str = 'BTN'
    pot: float = 3.0
    to_call: float = 0.0
    stack: float = 200.0  # chips remaining before acting
    effective_stack: float = 200.0
    min_raise_to: Optional[float] = None  # total contribution this street, if raise legal
    current_street_bet: float = 0.0       # total contribution by hero this street
    legal_actions: tuple[str,...] = ('fold','call','raise')
    opponents: int = 1
    preflop_limpers: int = 0
    last_aggressor: bool = False
    pot_cap: float = 800.0

@dataclass(frozen=True)
class BotDecision:
    action: str
    amount: float | None
    reason: str
    rule: str
    assumed_policy: bool = True


def _choose(ctx, preferred, amount, reason, rule):
    legal = set(ctx.legal_actions)
    if preferred not in legal:
        for fallback in ('check','call','fold'):
            if fallback in legal:
                return BotDecision(fallback,None,reason+' [legal-action fallback]',rule)
        raise ValueError('No supported legal action')
    if preferred in ('raise','bet'):
        if amount is None: raise ValueError('Bet amount required')
        if ctx.min_raise_to is not None and preferred == 'raise':
            amount = max(ctx.min_raise_to,amount)
        amount = round(min(amount, ctx.current_street_bet + ctx.stack),2)
        if amount <= ctx.current_street_bet + ctx.to_call:
            for fallback in ('call','check','fold'):
                if fallback in legal: return BotDecision(fallback,None,reason+' [insufficient chips to raise]',rule)
        return BotDecision(preferred,amount,reason,rule)
    return BotDecision(preferred,None,reason,rule)


def decide(profile: BotProfile, ctx: DecisionContext, rng: random.Random | None = None) -> BotDecision:
    """Policy v1: legal-action constrained, explainable, stochastic; NOT GTO or validated EV."""
    rng = rng or random.Random()
    if ctx.stack < 0 or ctx.to_call < 0 or ctx.pot < 0: raise ValueError('Negative monetary input')
    if len(set(ctx.hole + ctx.board)) != len(ctx.hole + ctx.board): raise ValueError('Duplicate cards')
    for c in ctx.hole + ctx.board: parse_card(c)
    if not ctx.board:
        ranks = sorted((parse_card(c)[0] for c in ctx.hole), reverse=True)
        suited = parse_card(ctx.hole[0])[1] == parse_card(ctx.hole[1])[1]
        # Sara's observed premium limp and Kurt's premium flat: occasional, not mandatory.
        if profile.key == 'sara' and ranks == [14, 13] and suited and ctx.to_call <= 2 and rng.random() < 0.70:
            return _choose(ctx, 'call' if ctx.to_call else 'check', None,
                           'AKs limp/call (observed action; frequency provisional)', 'PF_SARA_AKS_LIMP')
        if profile.key == 'kurt' and ranks == [14, 13] and 2 < ctx.to_call <= 20 and rng.random() < 0.70:
            return _choose(ctx, 'call', None, 'AK flat-call (observed action; frequency provisional)', 'PF_KURT_AK_FLAT')
        # Diana can flat three-bets with strong and playable hands, provided stacks support it.
        if profile.key == 'diana' and ctx.to_call >= 12 and ctx.to_call <= min(40, ctx.effective_stack * 0.16) and preflop_tier(list(ctx.hole)) <= 2 and rng.random() < 0.70:
            return _choose(ctx, 'call', None, 'Sticky flat versus large raise / possible three-bet (provisional)', 'PF_DIANA_STICKY_FLAT')
        tier = preflop_tier(list(ctx.hole))
        late = ctx.position.upper() in ('CO','BTN','SB')
        price = ctx.to_call / max(ctx.pot + ctx.to_call,1)
        shallow = ctx.effective_stack <= 80
        # Preflop jam: use a more selective value strategy at 20–40 BB.
        if ctx.to_call >= max(35,ctx.effective_stack*0.55):
            if tier == 0 or (tier == 1 and (profile.looseness > 0.1 or price < 0.30)):
                return _choose(ctx,'call',None,'Short-stack jam: strong hand against assumed range','PF_JAM_CALL')
            return _choose(ctx,'fold',None,'Short-stack jam: insufficient assumed equity','PF_JAM_FOLD')
        if ctx.to_call == 0:
            openable = tier <= (3 if late and profile.looseness >= 0 else 2)
            if openable and rng.random() < (0.77 + 0.12*profile.aggression):
                amount = max(profile.open_size, 6 + 2*ctx.preflop_limpers)
                return _choose(ctx,'raise' if 'raise' in ctx.legal_actions else 'bet',amount,
                               'Value/position-based opening; sizing profile-specific','PF_OPEN')
            return _choose(ctx,'check',None,'Declines open or checks option','PF_CHECK')
        # Avoid speculative calls versus short effective stacks and big prices.
        speculative = tier >= 3 or (tier == 2 and preflop_tier(list(ctx.hole)) == 2)
        if tier <= 1 and ctx.to_call <= max(20,ctx.effective_stack*0.12) and 'raise' in ctx.legal_actions and rng.random() < 0.35+profile.aggression*0.15:
            size = ctx.current_street_bet + ctx.to_call*3 + ctx.pot*0.4
            return _choose(ctx,'raise',size,'Strong holding: value three-bet candidate','PF_VALUE_3BET')
        if tier <= 2 and ctx.to_call <= min(ctx.effective_stack*0.12, 30):
            return _choose(ctx,'call',None,'Playable range and acceptable preflop price','PF_CALL')
        if tier == 3 and not shallow and ctx.to_call <= min(12,ctx.effective_stack/20) and late:
            return _choose(ctx,'call',None,'Speculative hand with deeper implied-odds potential','PF_SPEC_CALL')
        if tier == 4 and ctx.to_call <= 2 and profile.looseness >= 0.25:
            return _choose(ctx,'call',None,'Wide low-cost call from loose profile','PF_LOOSE_CALL')
        return _choose(ctx,'fold',None,'Preflop price/range/stack filter','PF_FOLD')
    features = hand_features(list(ctx.hole),list(ctx.board))
    cat = features['category']
    # Special observed postflop actions are conditional, not deterministic.
    if profile.key == 'david' and ctx.stack < 100 and features['top_pair'] and features['flush_draw'] and ctx.to_call <= ctx.stack and rng.random() < 0.60:
        if 'raise' in ctx.legal_actions or 'bet' in ctx.legal_actions:
            action = 'raise' if 'raise' in ctx.legal_actions else 'bet'
            return _choose(ctx, action, ctx.current_street_bet + ctx.stack,
                           'Short-stack top pair + flush draw shove (observed pattern, assumed frequency)', 'POST_DAVID_COMBO_SHOVE')
    if profile.key == 'sara' and len(ctx.board) == 4 and cat >= 2 and ctx.to_call == 0 and rng.random() < 0.60:
        return _choose(ctx, 'check', None, 'Strong-hand turn check (observed pattern, assumed frequency)', 'POST_SARA_TURN_CHECK')
    if profile.key == 'noa' and features['strong_draw'] and len(ctx.board) < 5 and ctx.to_call == 0 and rng.random() < 0.65:
        action = 'bet' if 'bet' in ctx.legal_actions else 'raise'
        return _choose(ctx, action, ctx.current_street_bet + min(ctx.pot * 0.65, max(0, ctx.pot_cap - ctx.pot)),
                       'Draw semi-bluff (GTO-aware heuristic; not solver output)', 'POST_NOA_SEMIBLUFF')
    if profile.key == 'thomas' and features['top_pair'] and ctx.to_call == 0 and rng.random() < 0.55:
        action = 'bet' if 'bet' in ctx.legal_actions else 'raise'
        return _choose(ctx, action, ctx.current_street_bet + min(ctx.pot, max(0,ctx.pot_cap-ctx.pot)),
                       'Top-pair pot-sized lead (observed example, frequency assumed)', 'POST_THOMAS_TOP_PAIR_LEAD')
    pressure = ctx.to_call/max(ctx.pot+ctx.to_call,1)
    effective_pot = min(ctx.pot,ctx.pot_cap)
    remaining_cap = max(0,ctx.pot_cap-effective_pot)
    if cat >= 2 or (features['top_pair'] and profile.aggression > 0.15):
        if ctx.to_call > 0:
            if cat >= 3 and 'raise' in ctx.legal_actions and rng.random() < 0.6+profile.aggression*0.15:
                size = ctx.current_street_bet+ctx.to_call+min(ctx.pot*0.7,remaining_cap)
                return _choose(ctx,'raise',size,'Strong made hand: value raise','POST_VALUE_RAISE')
            return _choose(ctx,'call',None,'Made hand continues versus bet','POST_VALUE_CALL')
        if remaining_cap > 0 and rng.random() < 0.7:
            size = ctx.current_street_bet + min(max(2,ctx.pot*(0.55+0.15*profile.aggression)),remaining_cap)
            return _choose(ctx,'bet' if 'bet' in ctx.legal_actions else 'raise',size,'Value bet with made hand','POST_VALUE_BET')
        return _choose(ctx,'check',None,'Checks strong hand for pot control/trap','POST_VALUE_CHECK')
    if features['top_pair']:
        if ctx.to_call and pressure <= 0.28+0.13*profile.call_stickiness:
            return _choose(ctx,'call',None,'Top pair continues at manageable price','POST_TOP_PAIR_CALL')
        return _choose(ctx,'fold' if ctx.to_call else 'check',None,'Top pair versus excessive pressure','POST_TOP_PAIR_CONTROL')
    if features['strong_draw'] and len(ctx.board) < 5:
        if ctx.to_call and pressure <= 0.20+0.06*profile.call_stickiness:
            return _choose(ctx,'call',None,'Draw continues at assumed price threshold','POST_DRAW_CALL')
        if not ctx.to_call and rng.random() < 0.20+0.15*profile.aggression and remaining_cap > 0:
            return _choose(ctx,'bet' if 'bet' in ctx.legal_actions else 'raise',
                           ctx.current_street_bet+min(ctx.pot*0.55,remaining_cap),'Semi-bluff with draw','POST_SEMIBLUFF')
    if ctx.to_call:
        if cat == 1 and pressure <= 0.12+0.15*profile.call_stickiness:
            return _choose(ctx,'call',None,'Weak pair bluff-catch at low price','POST_WEAK_PAIR_CALL')
        return _choose(ctx,'fold',None,'Insufficient hand strength against price','POST_FOLD')
    if remaining_cap > 0 and rng.random() < profile.bluff_rate:
        return _choose(ctx,'bet' if 'bet' in ctx.legal_actions else 'raise',
                       ctx.current_street_bet+min(ctx.pot*0.55,remaining_cap),'Occasional bluff from assumed profile frequency','POST_BLUFF')
    return _choose(ctx,'check',None,'No profitable assumed aggression','POST_CHECK')
