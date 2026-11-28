import unittest
from pluribus_action_context import reconstruct, action_order
class TestContext(unittest.TestCase):
    def test_open_threebet(self):
        h={'players':['SB','BB','Eddie','Joe','Pluribus','BTN'], 'blinds_or_straddles':[50,100,0,0,0,0], 'actions':['p3 cbr 200','p4 cbr 800']}
        x=reconstruct(h,2,100)
        self.assertEqual(x['pot_bb'],11.5)
        self.assertEqual(x['records']['Preflop'][0]['label'],'opens to 2 BB')
        self.assertEqual(x['records']['Preflop'][1]['label'],'3-bets to 8 BB')
        self.assertEqual(len(x['live_bets']),2)
    def test_turn_first_to_act(self):
        h={'players':['Pluribus','BB','LJ','HJ','CO','BTN'], 'blinds_or_straddles':[50,100,0,0,0,0], 'actions':['p3 f','p4 f','p5 cc','p6 f','p1 cc','p2 cc','d db 6h4d3d','p1 cc','p2 cc','p5 cc','d db 8s']}
        x=reconstruct(h,len(h['actions']),100)
        self.assertEqual(x['street'],'Turn')
        self.assertEqual(x['records']['Turn'],[])
        self.assertIn('first to act',action_order(h,0,len(h['actions']),100,['SB','BB','LJ','HJ','CO','BTN']))
        self.assertIn('2 opponent(s)',action_order(h,0,len(h['actions']),100,['SB','BB','LJ','HJ','CO','BTN']))
    def test_flop_percent(self):
        h={'players':['SB','BB','CO'], 'blinds_or_straddles':[50,100,0], 'actions':['p3 cbr 250','p1 f','p2 cc','d db Ah8d3c','p2 cc','p3 cbr 250']}
        x=reconstruct(h,len(h['actions']),100)
        self.assertIn('45.45% pot',x['records']['Flop'][-1]['label'])
if __name__=='__main__':unittest.main()
