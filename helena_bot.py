"""Original MCT bot logic; Fullhouse-style decide(state) interface (no copied code).
All frequencies are uncalibrated assumptions unless explicitly labeled otherwise.
"""
from dataclasses import dataclass
import random

@dataclass(frozen=True)
class HelenaLimpCaller:
    variant: str = 'baseline'
    limp_probability: float = .48
    call_at_10: float = .78
    size_decay: float = .045
    top_pair_donk: float = .35
    def __post_init__(self):
        if self.variant not in ('tighter','baseline','stickier'): raise ValueError('Unknown variant')
    def call_probability(self, raise_to):
        shift={'tighter':-.17,'baseline':0,'stickier':.13}[self.variant]
        return max(.02,min(.98,self.call_at_10+shift-self.size_decay*(raise_to-10)))
    def decide(self, game_state):
        """Return an action from MCT-supplied legal_actions only.
        state: street, situation, raise_to, legal_actions, seed or rng, board_pair.
        """
        rng=game_state.get('rng') or random.Random(game_state.get('seed',0))
        legal=game_state['legal_actions']
        situation=game_state.get('situation','')
        if situation=='first_in':
            choice='Call' if rng.random()<self.limp_probability else 'Fold'
        elif situation=='facing_isolation':
            choice='Call' if rng.random()<self.call_probability(game_state['raise_to']) else 'Fold'
        elif situation=='postflop_first_action':
            choice='Bet' if game_state.get('top_pair',False) and rng.random()<self.top_pair_donk else 'Check'
        else: choice='Check' if 'Check' in legal else 'Fold'
        if choice not in legal:
            choice='Check' if 'Check' in legal else ('Call' if 'Call' in legal else legal[0])
        return {'action':choice,'source':'assumption','variant':self.variant}
