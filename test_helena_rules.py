import random
from helena_rules import top_pair_medium_kicker, nut_flush_draw, decide_helena_rule
from simulation_3a_engine import Game

def test_h01():
    hole=['Kh','9s']; board=['Kd','7c','3h','2s','Jd']
    assert top_pair_medium_kicker(hole,board)
    assert not top_pair_medium_kicker(['Kh','As'],board)
    assert not top_pair_medium_kicker(['Kh','9s'],['Kd','7c','7h','2s','Jd'])
    assert decide_helena_rule(hole,board,'River',30,100,random.Random(1))[0]=='Call'
    assert decide_helena_rule(hole,board,'River',90,100,random.Random(1))[0] is None

def test_h02():
    hole=['As','9s']; board=['2s','7s','Kh']
    assert nut_flush_draw(hole,board)
    assert not nut_flush_draw(['Ks','9s'],board)
    assert not nut_flush_draw(hole,['2s','7s','Ks'])
    assert decide_helena_rule(hole,board,'Flop',25,35,random.Random(1))[0]=='Call'

def test_randomized_hand_conservation():
    for seed in range(30):
        game=Game(seed=seed)
        original=sum(p.stack for p in game.players)+game.pot
        for _ in range(300):
            if game.finished:break
            if game.turn==0:
                legal=game.legal(0)
                if 'Check' in legal:game.act(0,'Check')
                elif 'Call' in legal:game.act(0,'Call')
                else:game.act(0,'Fold')
            else:game.bot_step()
        assert game.finished
        assert sum(p.stack for p in game.players)==original
