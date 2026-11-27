import json, tempfile
from pathlib import Path
from hand_history import HandHistory
from mastery_engine import score_event,summarize,skill_weights
from pokerbench_adapter import load_sample,normalize_action

def test_coaching_score_is_separate():
    e={'track':'Coaching alignment','agreed':True,'category':'Missing the Flop'}
    assert score_event(e)==100
    d=summarize([e]);assert d['Coaching alignment']['Bluffing']['score']==100
    assert d['Verified GTO']['Bluffing']['score'] is None

def test_no_fake_gto():
    assert score_event({'track':'Verified GTO','agreed':True}) is None
    assert score_event({'track':'Verified GTO','solver_verified':True,'ev_regret_bb':0.5})==90
    assert score_event({'track':'Modeled exploit','ev_regret_bb':0}) is None

def test_history_roundtrip():
    with tempfile.TemporaryDirectory() as d:
        a=HandHistory(Path(d)/'a.sqlite')
        a.add('helena_drill',{'track':'Coaching alignment','agreed':False},'Cold deck',event_id='x')
        assert len(a.rows())==1
        b=HandHistory(Path(d)/'b.sqlite');b.restore(a.backup());b.restore(a.backup())
        assert len(b.rows())==1 and b.rows()[0]['payload']['agreed'] is False

def test_pokerbench_import():
    data=b'instruction,output\n"Pot is 12. Hero?",fold\n"Hero is checked to",bet 18\n'
    r=load_sample(data,'test.csv')
    assert len(r)==2 and r[1]['action']=='bet'
    assert normalize_action('call 5')=='call'

def test_reject_bad_import():
    try:load_sample(b'{"hello":true}','x.json')
    except ValueError:pass
    else:raise AssertionError('Expected validation error')
