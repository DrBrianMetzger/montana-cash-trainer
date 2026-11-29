from high_stakes_pot import add_street_pots


def test_garrett_hand():
    streets = [
        {'street':'preflop','pot_bb':None,'actions':[
            {'player':'HJ','action':'raise','amount_bb':3},
            {'player':'CO','action':'fold'}, {'player':'BTN','action':'fold'},
            {'player':'SB','action':'fold'},
            {'player':'Garrett Adelstein','action':'raise','amount_bb':12.5},
            {'player':'HJ','action':'call'}]},
        {'street':'flop','pot_bb':None,'actions':[
            {'player':'Garrett Adelstein','action':'check'},
            {'player':'HJ','action':'bet','amount_bb':10},
            {'player':'Garrett Adelstein','action':'call'}]},
        {'street':'turn','pot_bb':None,'actions':[
            {'player':'Garrett Adelstein','action':'check'},
            {'player':'HJ','action':'bet','amount_bb':30},
            {'player':'Garrett Adelstein','action':'fold'}]}
    ]
    seats = [{'player':'Garrett Adelstein','position':'BB'},
             {'player':'HJ','position':'HJ'}, {'player':'CO','position':'CO'},
             {'player':'BTN','position':'BTN'}, {'player':'SB','position':'SB'}]
    assert not add_street_pots(streets,seats,200,100,200,'Game: 100/200, ante 200\nBB ante 200')
    assert [s['pot_bb'] for s in streets] == [2.5,26.5,46.5]
    assert add_street_pots([{'street':'preflop','pot_bb':None,'actions':[]}],seats,200,100,200,'Game: 100/200, ante 200')

if __name__ == '__main__':
    test_garrett_hand()
    print('Pot tests passed')
