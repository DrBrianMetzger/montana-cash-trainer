import ast
import unittest
from pathlib import Path

class FlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=Path(__file__).with_name("pluribus_trainer.py").read_text()
        cls.tree=ast.parse(cls.source)
    def test_end_of_hand_branch(self):
        self.assertIn("if cursor == len(decisions):",self.source)
    def test_no_mid_hand_reveal(self):
        self.assertNotIn("Correct prediction · +10",self.source)
        self.assertNotIn("Pluribus actually",self.source)
    def test_submit_advances(self):
        self.assertIn("st.session_state.pb_cursor=cursor+1",self.source)
    def test_hand_summary(self):
        self.assertIn("Hand complete · Pluribus scorecard",self.source)
        self.assertIn("mistake_insight(completed)",self.source)

if __name__=="__main__":
    unittest.main()
