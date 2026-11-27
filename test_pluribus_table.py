import sys, types, unittest
sys.modules.setdefault('streamlit',types.ModuleType('streamlit'))
from pluribus_table import state_at, split_cards, card_html
class Tests(unittest.TestCase):
    def setUp(self):
        self.h={'players':['A','B'],'starting_stacks':[1000,1000],'blinds_or_straddles':[50,100], 'antes':[0,0], 'actions':['d dh p1 AsKs','d dh p2 QdQc','p1 cbr 250','p2 cc','d db Ah7d2s','p1 cbr 300','p2 f']}
    def test_preflop(self):
        s=state_at(self.h,3)
        self.assertEqual(s['pot'],350)
        self.assertEqual(s['latest_bettor'],0)
        self.assertEqual(s['latest_amount'],200)
    def test_call(self):
        s=state_at(self.h,4)
        self.assertEqual(s['pot'],500)
    def test_flop(self):
        s=state_at(self.h,6)
        self.assertEqual(s['pot'],800)
        self.assertEqual(s['board'],['Ah','7d','2s'])
    def test_cards(self):
        self.assertEqual(split_cards('AsKh'),['As','Kh'])
        self.assertEqual(card_html('garbage'),'')
if __name__=='__main__': unittest.main()
