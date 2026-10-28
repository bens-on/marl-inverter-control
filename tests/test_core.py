import math
import unittest
from grid_controller.core import Snapshot, project_action, shared_reward, volt_var

class PhysicalContracts(unittest.TestCase):
    def test_capability_over_action_grid(self):
        for s in (1, 100, 500):
            for a in (0, s/2, s, 2*s):
                for p in (-1, 0, .5, 1, 2):
                    for q in (-2, -.5, 0, .5, 2):
                        x = project_action(p, q, a, s)
                        self.assertLessEqual(x.p_kw, min(a, s))
                        self.assertGreaterEqual(x.p_kw, 0)
                        self.assertLessEqual(x.p_kw**2+x.q_kvar**2, s*s+1e-8)
    def test_full_active_power_has_no_reactive_headroom(self):
        self.assertEqual(project_action(1, 1, 100, 100).q_kvar, 0)
    def test_invalid_values(self):
        for args in ((math.nan,0,1,1), (1,0,-1,1), (1,0,1,0)):
            with self.assertRaises(ValueError): project_action(*args)
    def test_reward_components(self):
        r = shared_reward(Snapshot((.90,1.10), (1.5,), 1, True), (100,), (50,))
        self.assertAlmostEqual(r.voltage_penalty, 1)
        self.assertAlmostEqual(r.thermal_penalty, .25)
        self.assertAlmostEqual(r.total, -13)
    def test_nominal_and_night(self):
        self.assertEqual(shared_reward(Snapshot((1,), (0,), 0, True), (0,), (0,)).total, 0)
    def test_failure_is_explicit(self):
        self.assertTrue(shared_reward(Snapshot((), (), 0, False), (1,), (1,)).solver_failed)
    def test_baseline_direction(self):
        self.assertEqual(volt_var(.95), 1)
        self.assertEqual(volt_var(1), 0)
        self.assertEqual(volt_var(1.05), -1)

if __name__ == '__main__': unittest.main()
