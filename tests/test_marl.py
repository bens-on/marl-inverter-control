import unittest
import numpy as np
import torch
from grid_controller.marl import Environment,Actor,Critic
class MarlTests(unittest.TestCase):
    def test_environment(self):
        e=Environment();o,s=e.reset()
        self.assertEqual(o.shape,(3,5));self.assertEqual(s.shape,(35,))
        r,info=e.step(np.array([[1,0]]*3))
        np.testing.assert_allclose(info['p_kw'],400,atol=.02)
        self.assertTrue(np.isfinite(r))
        with self.assertRaises(ValueError):e.step(np.zeros((2,2)))
    def test_network_shapes_and_bounds(self):
        a=Actor();x=torch.zeros(3,5)
        y,lp=a.sample(x)
        self.assertTrue(torch.all((y[:,0]>=0)&(y[:,0]<=1)))
        self.assertTrue(torch.all(abs(y[:,1])<=1))
        self.assertEqual(lp.shape,(3,))
        self.assertEqual(Critic()(torch.zeros(4,35)).shape,(4,))
