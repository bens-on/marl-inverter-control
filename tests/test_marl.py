import unittest
import numpy as np
import torch
from grid_controller.marl import Environment,Actor,Critic
from grid_controller.thermal import MARGIN, ROOT, study_ratings, _phase_amp
import opendssdirect as dss
class MarlTests(unittest.TestCase):
    def test_environment(self):
        e=Environment();o,s=e.reset()
        self.assertEqual(o.shape,(3,5));self.assertEqual(s.shape,(35,))
        r,info=e.step(np.array([[1,0]]*3))
        np.testing.assert_allclose(info['p_kw'],400,atol=.02)
        self.assertEqual(len(info['branch_loading_pu']),32)
        self.assertGreater(info['max_loading_pu'],0)
        self.assertTrue(np.isfinite(r))
        with self.assertRaises(ValueError):e.step(np.zeros((2,2)))
    def test_network_shapes_and_bounds(self):
        a=Actor();x=torch.zeros(3,5)
        y,lp=a.sample(x)
        self.assertTrue(torch.all((y[:,0]>=0)&(y[:,0]<=1)))
        self.assertTrue(torch.all(abs(y[:,1])<=1))
        self.assertEqual(lp.shape,(3,))
        self.assertEqual(Critic()(torch.zeros(4,35)).shape,(4,))
    def test_provisional_ampacity_is_shared_headroom_above_base_current(self):
        ratings=study_ratings()
        self.assertEqual(len(ratings),32)
        self.assertEqual(len(set(ratings.values())),1)
        dss.Text.Command(f'Redirect "{ROOT / "data/feeders/ieee33/Master.dss"}"')
        dss.Solution.Solve()
        peak=max(_phase_amp(name) for name in ratings)
        self.assertAlmostEqual(next(iter(ratings.values())), MARGIN*peak, places=6)
