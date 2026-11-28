import unittest
from helena_player_pool import clean_name, card_text, ROSTER, ADAM

class PoolTests(unittest.TestCase):
    def test_roster(self): self.assertEqual(len(ROSTER),13)
    def test_alias(self): self.assertEqual(clean_name(' Tina  '),'Tina')
    def test_blank(self):
        with self.assertRaises(ValueError):clean_name('  ')
    def test_cards(self): self.assertEqual(card_text(' 98o '),'98o')
    def test_adam(self): self.assertIn('tournament',ADAM)

if __name__=='__main__':unittest.main()
