import sys, types, unittest
sys.modules.setdefault("streamlit",types.ModuleType("streamlit"))
from pluribus_table import infer_positions

class TestPositions(unittest.TestCase):
    def test_standard(self):
        h={"players":list("ABCDEF"),"blinds_or_straddles":[50,100,0,0,0,0],"actions":["p3 f"]}
        self.assertEqual(infer_positions(h),["SB","BB","UTG","HJ","CO","BTN"])
    def test_wraparound_sb_at_seat_6(self):
        h={"players":list("ABCDEF"),"blinds_or_straddles":[100,0,0,0,0,50],"actions":["p2 f"]}
        self.assertEqual(infer_positions(h),["BB","UTG","HJ","CO","BTN","SB"])
    def test_wraparound_sb_at_seat_5(self):
        h={"players":list("ABCDEF"),"blinds_or_straddles":[0,0,0,0,50,100],"actions":["p1 f"]}
        self.assertEqual(infer_positions(h),["UTG","HJ","CO","BTN","SB","BB"])
    def test_ambiguous(self):
        h={"players":list("ABCDEF"),"blinds_or_straddles":[0,0,0,0,0,0],"actions":["p1 f"]}
        self.assertIsNone(infer_positions(h))
if __name__=="__main__": unittest.main()
