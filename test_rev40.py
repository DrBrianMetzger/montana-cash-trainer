import sys
sys.path.insert(0,'montana-cash-trainer-main')
from handlogger_engine import actor_order, status, append_action

def test_threebet():
    order=[1,2,3,4,5,6]
    events=[]
    for n,a in [(1,'R'),(2,'C'),(3,'R')]:
        events=append_action(events,order,'preflop',n,a,str(n),str(n))
    assert status(events,order,'preflop')['pending']==[4,5,6,1,2]
    events=append_action(events,order,'preflop',1,'R','1','1')
    assert status(events,order,'preflop')['pending']==[2,3]
    assert status(events,order,'preflop')['inferred_folds']==[4,5,6]

def test_skip():
    order=[1,2,3,4]
    events=append_action([],order,'preflop',3,'C','3','3')
    assert status(events,order,'preflop')['inferred_folds']==[1,2]

def test_order():
    m={i:str(i) for i in range(1,7)}
    assert actor_order(m,6,'preflop')==[3,4,5,6,1,2]
    assert actor_order(m,6,'flop')==[1,2,3,4,5,6]

if __name__=='__main__':
    test_threebet();test_skip();test_order();print('Rev4 engine tests pass')
