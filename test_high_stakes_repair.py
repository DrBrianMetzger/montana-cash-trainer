"""Regression tests: no destructive repair of promoted hands."""
import unittest
from test_high_stakes_transfer import HAND
from high_stakes_log import build_promoted_hand, merge_verified_hand, verify_repair_preserves_data

class TestRepair(unittest.TestCase):
    def setUp(self):
        self.record = {'id': 'garrett-regression', 'player': 'Garrett Adelstein', 'shorthand': HAND}
        self.original, errors = build_promoted_hand(self.record)
        self.assertFalse(errors, errors)

    def test_preserve_stacks_after_ante_edit(self):
        corrected = HAND.replace('Stacks:\nGarrett BB: 377000\nHJ: 15000\n', '').replace('ante 200', 'BB ante 200')
        replacement, errors = build_promoted_hand(dict(self.record, shorthand=corrected))
        self.assertFalse(errors, errors)
        merged = merge_verified_hand(self.original, replacement)
        self.assertFalse(verify_repair_preserves_data(self.original, merged))
        seats = {s['player']: s['stack_bb'] for s in merged['seats']}
        self.assertEqual(seats['Garrett Adelstein'], 1885)
        self.assertEqual(seats['HJ'], 75)
        self.assertEqual(merged['effective_stack_bb_by_postflop_opponent']['Garrett Adelstein']['HJ'], 75)
        self.assertEqual(merged['streets'][0]['pot_bb'], 2.5)
        self.assertEqual(merged['streets'][1]['pot_bb'], 26.5)
        self.assertEqual(merged['streets'][2]['pot_bb'], 46.5)

    def test_missing_stacks_cannot_be_saved_when_not_in_database(self):
        corrected = HAND.replace('Stacks:\nGarrett BB: 377000\nHJ: 15000\n', '')
        replacement, errors = build_promoted_hand(dict(self.record, shorthand=corrected))
        self.assertFalse(errors, errors)
        self.assertTrue(verify_repair_preserves_data(replacement, replacement))

if __name__ == '__main__': unittest.main()
