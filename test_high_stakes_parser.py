import unittest
from high_stakes_parser import parse_hand

SAMPLE = '''game 100 200 200 ante
HJ opened 600 with Jc9c, pot total $1100
CO, Button, SB fold
Garrett in BB raises to $2500 with AsQd. Pot total is now $3400.
HJ calls. Flop 6h 8h 7s
Garrett checks
HJ bets $2000, pot is $7300. Garrett calls. Pot $9300
Jd on turn
Garrett checks turn.
HJ bets $6000. Garrett folds'''

class ParserTests(unittest.TestCase):
    def test_garrett_streets_and_actions(self):
        result=parse_hand(SAMPLE)
        rows=result['rows']
        acts=[(r['street'],r['actor'],r['action']) for r in rows if r['type']=='action']
        self.assertIn(('Preflop','HJ','raise'),acts)
        self.assertIn(('Preflop','Garrett in BB','raise'),acts)
        self.assertIn(('Flop','HJ','bet'),acts)
        self.assertIn(('Flop','Garrett','call'),acts)
        self.assertIn(('Turn','HJ','bet'),acts)
        self.assertIn(('Turn','Garrett','fold'),acts)
        self.assertEqual(result['validation']['verified_actions'],12)
        self.assertFalse(result['validation']['ready_for_automatic_promotion'])
    def test_notes_not_actions(self):
        p=parse_hand('General read: aggressive player; unknown stacks')
        self.assertEqual(p['validation']['verified_actions'],0)
        self.assertFalse(p['validation']['ready_for_automatic_promotion'])

if __name__=='__main__': unittest.main()
