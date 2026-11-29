import random
import unittest
from simulation_3a_engine import Game, Player, evaluate

class Simulation3ATests(unittest.TestCase):
    def test_hand_ranking(self):
        self.assertGreater(evaluate(['As','Ks','Qs','Js','Ts','2c','3d']),evaluate(['Ah','Ad','Ac','As','2d','3h','4c']))
    def test_200_random_full_hands(self):
        for seed in range(200):
            g=Game(seed=seed);start=sum(p.stack+p.total for p in g.players)
            for _ in range(1000):
                if g.finished:break
                acts=g.legal(g.turn)
                a=random.Random(seed*1000+_).choice(acts)
                if a in ('Bet','Raise'):
                    target=min(g.max_target(g.turn),max(g.current_bet+g.last_full_raise,g.players[g.turn].street_paid+1))
                    try:g.act(g.turn,a,target)
                    except ValueError:g.act(g.turn,'Call' if 'Call' in acts else 'Check')
                else:g.act(g.turn,a)
            self.assertTrue(g.finished)
            self.assertLessEqual(g.pot,800)
            self.assertEqual(sum(p.stack for p in g.players),start)
            self.assertEqual(sum(p['amount'] for p in g.pots),g.pot)
    def test_side_pot_short_stack(self):
        g=Game(stacks=[100,100,100,100],seed=1)
        for p,v in zip(g.players,[100,250,250,0]):
            p.total=v;p.folded=v==0;p.dealt=True;p.stack=0
        g.pot=600;g.board=['2s','3s','4s','5h','9c']
        g.players[0].hole=['As','Kd'];g.players[1].hole=['Kh','Kc'];g.players[2].hole=['Qh','Qc']
        g._settle()
        self.assertEqual([p['amount'] for p in g.pots],[300,300])
        self.assertEqual(g.winnings[0],300)
        self.assertEqual(g.winnings[1],300)
        self.assertEqual(sum(g.winnings.values()),600)

if __name__=='__main__':unittest.main()
