import random
import unittest
from pluribus_adaptive import normalize_record, summarize_records, choose_adaptive, priority, weakest_categories

class AdaptiveTests(unittest.TestCase):
    def test_category_tracking(self):
        rec=[dict(guess='Bet / raise',actual='Check / call',street='Turn',position='BB',spot='No bet yet',confidence=5),
             dict(guess='Check / call',actual='Fold',street='Turn',position='BB',spot='Facing a bet',confidence=5),
             dict(guess='Fold',actual='Fold',street='Flop',position='BB',spot='Facing a bet',confidence=3)]
        groups=summarize_records(rec)
        self.assertEqual(groups['street','Turn']['n'],2)
        self.assertEqual(groups['street','Turn']['correct'],0)
        self.assertEqual(groups['spot','No bet yet']['confident_misses'],1)
    def test_no_data_not_forced_weak(self):
        self.assertEqual(priority({'street':'Turn'},{}),1.0)
        self.assertEqual(weakest_categories([]),[])
    def test_weight_mistake(self):
        rec=[dict(guess='Fold',actual='Check / call',street='Turn',position='BB',spot='Facing a bet',confidence=5)]*12
        from pluribus_adaptive import summarize_records
        s=summarize_records(rec)
        self.assertGreater(priority({'street':'Turn','position':'BB','spot':'Facing a bet'},s),
                           priority({'street':'Flop','position':'CO','spot':'Unopened pot'},s))
    def test_no_repeats(self):
        rows=[dict(id=str(i),street='Turn',position='BB',spot='Facing a bet') for i in range(10)]
        a=choose_adaptive(rows,set(),[],random.Random(8))
        b=choose_adaptive(rows,{a['id']},[],random.Random(8))
        self.assertNotEqual(a['id'],b['id'])
    def test_empty(self):
        self.assertIsNone(choose_adaptive([],set(),[]))
    def test_confidence_clamped(self):
        self.assertEqual(normalize_record(dict(street='Turn',guess='Fold',actual='Fold',confidence=99))['confidence'],5)
if __name__=='__main__': unittest.main()
