import json
import unittest
import numpy as np
from grid_controller.marl import ROOT
from grid_controller.adaptive_scenarios import SpatialEnvironment, region
from grid_controller.core import volt_var
from grid_controller.feeder import read_case, reference_flow

UNIFORM = [(p, q) for p in (1.0, 0.5) for q in (-1.0, -0.5, 0.0, 0.5, 1.0)]
VIOLATION = 0.005


class AdaptiveScenarioTests(unittest.TestCase):
    def test_four_and_five_region_maps(self):
        self.assertEqual([region(b, 4) for b in (1, 6, 7, 18, 19, 25, 26, 33)], [0, 0, 1, 1, 2, 2, 3, 3])
        self.assertEqual([region(b, 5) for b in (1, 6, 7, 18, 19, 22, 23, 25, 26, 33)], [0, 0, 1, 1, 2, 2, 3, 3, 4, 4])
        with self.assertRaises(ValueError):
            region(1, 6)

    def test_four_region_case_still_loads(self):
        env = SpatialEnvironment()
        voltages = env.reset(dict(source_pu=1.0, regional_load=[1, 1, 1, 1], solar=[1, 1, 1], pv_nameplate_kw=400, inverter_kva=500))
        self.assertEqual(len(voltages), 33)

    def test_five_region_opposing_laterals_load(self):
        env = SpatialEnvironment()
        voltages = env.reset(dict(
            source_pu=1.0,
            regional_load=[0.4, 0.4, 1.5, 0.3, 0.4],
            solar=[0.5, 0.5, 0.5],
            pv_nameplate_kw=400,
            inverter_kva=500,
        ))
        self.assertEqual(len(voltages), 33)
        self.assertTrue(np.all(np.isfinite(voltages)))

    def test_collection_gate_is_honest(self):
        manifest = json.loads((ROOT / 'configs/adaptive_witnesses.json').read_text())
        report = json.loads((ROOT / 'results/coordination_gap/report.json').read_text())
        selected = manifest['selected']
        if report['collection_accepted']:
            self.assertGreaterEqual(len(selected), 3)
            env = SpatialEnvironment()
            q = []
            for entry in selected:
                voltages = env.reset(entry['scenario'])
                for p, frac in UNIFORM:
                    _, result = env.step(np.array([[p, frac]] * 3))
                    self.assertGreater(result['worst_exceedance_pu'], VIOLATION)
                local = np.array([[1.0, volt_var(voltages[b - 1])] for b in (6, 18, 33)])
                _, result = env.step(local)
                self.assertGreater(result['worst_exceedance_pu'], VIOLATION)
                _, result = env.step(entry['coordinated']['actions'])
                self.assertLessEqual(result['worst_exceedance_pu'], 1e-6)
                self.assertLessEqual(env.verify(result), 1e-6)
                actions = np.array(entry['coordinated']['actions'])
                self.assertTrue(np.ptp(actions[:, 1]) >= 0.25 or (np.any(actions[:, 0] < 0.99) and np.any(actions[:, 0] >= 0.99)))
                q.append(entry['coordinated']['q_kvar'])
            q = np.array(q)
            self.assertTrue(np.any(q > 50) and np.any(q < -50))
            a, b = selected[0], selected[1]
            env.reset(b['scenario'])
            _, result = env.step(a['coordinated']['actions'])
            self.assertGreater(result['worst_exceedance_pu'], VIOLATION)
        else:
            self.assertEqual(selected, [])
            self.assertGreaterEqual(report['examined'], 100)
            self.assertEqual(report['status_counts'].get('accepted_candidate', 0), 0)

    def test_original_rating_extreme_is_beyond_constant_and_volt_var(self):
        env = SpatialEnvironment()
        voltages = env.reset(dict(
            source_pu=1.0,
            regional_load=[0.2, 0.15, 1.9, 2.0, 1.8],
            solar=[0.2, 1.0, 0.2],
            pv_nameplate_kw=400,
            inverter_kva=500,
        ))
        for p, frac in UNIFORM:
            _, result = env.step(np.array([[p, frac]] * 3))
            self.assertGreater(result['worst_exceedance_pu'], VIOLATION)
        local = np.array([[1.0, volt_var(voltages[b - 1])] for b in (6, 18, 33)])
        _, result = env.step(local)
        self.assertGreater(result['worst_exceedance_pu'], VIOLATION)

    def test_slack_reference_no_load(self):
        buses, branches = read_case(ROOT / 'data/feeders/ieee33/source/case33bw.m')
        v, loss = reference_flow(buses, branches, multiplier=0, slack_pu=1.04)
        np.testing.assert_allclose(v, 1.04)
        self.assertEqual(loss, 0)
        with self.assertRaises(ValueError):
            reference_flow(buses, branches, slack_pu=-1)
