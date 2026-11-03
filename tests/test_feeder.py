import tempfile
import unittest
from pathlib import Path
import numpy as np
from grid_controller.feeder import read_case, convert, reference_flow

SOURCE = Path(__file__).resolve().parents[1]/'data/feeders/ieee33/source/case33bw.m'

class FeederTests(unittest.TestCase):
    def test_source_totals_and_topology(self):
        buses, branches = read_case(SOURCE)
        self.assertAlmostEqual(buses[:, 2].sum(), 3715)
        self.assertAlmostEqual(buses[:, 3].sum(), 2300)
        self.assertEqual(int(branches[:, 10].sum()), 32)
    def test_no_load_reference(self):
        v, loss = reference_flow(*read_case(SOURCE), multiplier=0)
        np.testing.assert_allclose(v, 1)
        self.assertEqual(loss, 0)
    def test_base_reference(self):
        v, loss = reference_flow(*read_case(SOURCE))
        self.assertEqual(int(v.argmin()+1), 18)
        self.assertAlmostEqual(v.min(), .91309, places=5)
        self.assertAlmostEqual(loss, 202.677, places=2)
    def test_reject_wrong_units(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'wrong.m'
            path.write_text(SOURCE.read_text().replace('specified in ohms here', 'in per unit'))
            with self.assertRaises(ValueError): read_case(path)
    def test_generated_model_against_reference(self):
        import opendssdirect as dss
        with tempfile.TemporaryDirectory() as folder:
            master = convert(SOURCE, folder)
            dss.Text.Command(f'Redirect "{master}"')
            self.assertTrue(dss.Solution.Converged())
            reference, losses = reference_flow(*read_case(SOURCE))
            for bus in range(1, 34):
                dss.Circuit.SetActiveBus(f'bus{bus}')
                np.testing.assert_allclose(dss.Bus.puVmagAngle()[::2], reference[bus-1], atol=1e-6, rtol=0)
            self.assertAlmostEqual(dss.Circuit.Losses()[0]/1000, losses, delta=.01)
            dss.Basic.ClearAll()
