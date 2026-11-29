import random
from helena_rules import missed_nut_flush_draw_no_showdown, decide_helena_h03

HOLE=['As','7s']
MISSED=['2s','Ks','9d','4c','Jh']
HIT=['2s','Ks','9d','4c','Js']
PAIR=['2s','Ks','9d','4c','7h']

def test_detection():
    assert missed_nut_flush_draw_no_showdown(HOLE,MISSED)
    assert not missed_nut_flush_draw_no_showdown(HOLE,HIT)
    assert not missed_nut_flush_draw_no_showdown(HOLE,PAIR)

def test_passive_frequency():
    r=random.Random(7)
    actions=[decide_helena_h03(HOLE,MISSED,'River',0,r)[0] for _ in range(10000)]
    assert 0.88 < actions.count('Check')/len(actions) < 0.92
    r=random.Random(8)
    actions=[decide_helena_h03(HOLE,MISSED,'River',20,r)[0] for _ in range(10000)]
    assert 0.88 < actions.count('Fold')/len(actions) < 0.92

def test_not_pre_river():
    assert decide_helena_h03(HOLE,MISSED[:4],'Turn',0,random.Random(1))==(None,None)
