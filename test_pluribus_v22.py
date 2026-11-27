import unittest
from pluribus_metrics import summarize, confusion_matrix, mistake_insight, coaching_feedback, recent_agreement

class TestFeedback(unittest.TestCase):
    def setUp(self):
        self.rows=[{'hand_key':'a','guess':'Bet / raise','actual':'Fold','street':'Flop','confidence':5},
                   {'hand_key':'b','guess':'Fold','actual':'Fold','street':'River','confidence':2},
                   {'hand_key':'c','guess':'Check / call','actual':'Bet / raise','street':'Turn','confidence':4}]
    def test_accuracy(self):
        m=summarize(self.rows)
        self.assertEqual(m['overall']['hits'],1)
        self.assertEqual(m['overall']['accuracy'],33.3)
    def test_matrix(self):
        self.assertEqual(confusion_matrix(self.rows)['Bet / raise']['Fold'],1)
    def test_coaching(self):
        self.assertIn('highly confident',coaching_feedback('Fold','Bet / raise','Turn',5))
    def test_recent(self):
        self.assertEqual(recent_agreement(self.rows,2)['accuracy'],50.0)
    def test_dedupe(self):
        self.assertEqual(summarize(self.rows+[self.rows[0]])['overall']['n'],3)
    def test_insight(self):
        self.assertTrue(mistake_insight(self.rows))
if __name__=='__main__': unittest.main()
