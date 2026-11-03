import importlib.util
from pathlib import Path
import unittest
import opendssdirect as dss

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('single_inverter_check', ROOT/'scripts/check_single_inverter.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class SingleInverterTests(unittest.TestCase):
    def tearDown(self):
        dss.Basic.ClearAll()

    def test_fixed_power_and_reactive_voltage_response(self):
        reports = module.run_comparison()
        self.assertEqual(len(reports), 3)
        for r in reports:
            self.assertAlmostEqual(r['p_delivered_kw'], 400, delta=.001)
            self.assertAlmostEqual(r['q_delivered_kvar'], r['q_requested_kvar'], delta=.001)
            self.assertLess(r['max_reference_error_pu'], 1e-6)
        self.assertLess(reports[0]['local_voltage_pu'], reports[1]['local_voltage_pu'])
        self.assertLess(reports[1]['local_voltage_pu'], reports[2]['local_voltage_pu'])

    def test_base_model_still_has_no_pv(self):
        dss.Text.Command(f'Redirect "{ROOT / "data/feeders/ieee33/Master.dss"}"')
        self.assertEqual(dss.PVsystems.Count(), 0)
        self.assertTrue(dss.Solution.Converged())
