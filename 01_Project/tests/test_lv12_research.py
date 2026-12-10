import copy
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
from grid_controller.lv12 import LV12Environment, ROOT
from grid_controller.lv12_availability import AvailabilityProbe
from grid_controller.lv12_control import centralized_search, fixed_q_actions
from grid_controller.lv12_reference import PassiveReference
from grid_controller.lv12_profiles import read_profiles, summarize


class LV12ResearchTests(unittest.TestCase):
    def test_reference_matches_nonuniform_delivered_power(self):
        env = LV12Environment(tolerance=1e-9, algorithm="newton")
        env.reset("external", "line_to_line")
        load = np.linspace(0.2, 0.6, 12)
        env.solve(load, 0.8)
        r = env.dispatch(np.array([[0.8, (-1) ** i * 0.4] for i in range(12)]))
        self.assertTrue(r["success"])
        reference = PassiveReference().verify(r, load)
        self.assertLess(reference["max_voltage_error_pu"], 1e-6)
        self.assertLess(reference["current_balance_residual_a"], 1e-4)

    def test_nominal_ac_availability_is_isolated_and_clipped(self):
        env = LV12Environment()
        env.reset()
        env.solve(0.5, 0.7)
        voltage = env.engine.Circuit.AllBusVolts()
        probe = AvailabilityProbe(env.pv_specs)
        for solar, expected in ((0, 0), (0.5, 4.2), (1, 8.4), (1.2, 8.4)):
            values = probe.measure(solar)
            np.testing.assert_allclose(list(values.values()), expected, atol=1e-6)
        np.testing.assert_array_equal(env.engine.Circuit.AllBusVolts(), voltage)

    def test_reference_replays_valid_capability_limited_actions(self):
        env = LV12Environment()
        env.reset("external", "line_to_line")
        env.solve(0.5, 1)
        available = AvailabilityProbe(env.pv_specs).measure(1)
        start = fixed_q_actions(env, available, -1)
        result = centralized_search(env, available, [start], maxiter=4)
        self.assertTrue(result["result"]["success"])
        self.assertLess(result["result"]["max_delivery_error_kw_kvar"], 0.02)
        replay = env.dispatch(result["actions"])
        self.assertAlmostEqual(
            replay["total_p_kw"], result["result"]["total_p_kw"], places=5
        )

    def test_profiles_require_complete_days_no_leakage_or_gaps(self):
        path = ROOT / "configs/lv12_learning_profiles_v1.json"
        good = read_profiles(path)
        for mutate in (
            lambda p: p["splits"]["validation"].append(p["splits"]["training"][0]),
            lambda p: p["days"][0]["samples"].pop(),
            lambda p: p["days"][0]["samples"][1].update(
                timestamp=p["days"][0]["samples"][0]["timestamp"]
            ),
            lambda p: p["days"][0]["samples"][0].update(
                timestamp="2026-06-15T00:00:00"
            ),
            lambda p: p["days"][0]["samples"][0].update(load_kw=[1] * 11),
        ):
            bad = copy.deepcopy(good)
            mutate(bad)
            with tempfile.TemporaryDirectory() as folder:
                f = Path(folder) / "bad.json"
                f.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    read_profiles(f)

    def test_energy_uses_duration_and_exposes_missing_intervals(self):
        def row(hours, p, valid=True):
            return dict(
                duration_seconds=hours * 3600,
                available_ac_kw={"pv": 4.0},
                accounting_valid=valid,
                result=dict(
                    pv_power={"pv": dict(p_kw=p)},
                    losses_kw=0.2,
                    worst_exceedance_pu=0.0,
                ),
            )

        complete = summarize([row(0.5, 2), row(1.5, 3)])
        self.assertAlmostEqual(complete["available_kwh"], 8)
        self.assertAlmostEqual(complete["delivered_kwh"], 5.5)
        self.assertAlmostEqual(complete["curtailed_kwh"], 2.5)
        self.assertAlmostEqual(complete["losses_kwh"], 0.4)
        partial = summarize([row(0.5, 2), row(1.5, 3, False)])
        self.assertIsNone(partial["curtailed_kwh"])
        self.assertEqual(partial["failed_hours"], 1.5)
        self.assertAlmostEqual(partial["curtailed_kwh_lower_bound"], 1)
        self.assertAlmostEqual(partial["curtailed_kwh_upper_bound"], 7)

    def test_failed_solve_never_exposes_valid_voltages(self):
        env = LV12Environment(max_iterations=1)
        env.reset("unity", "line_to_line")
        r = env.solve(0, 1)
        self.assertFalse(r["success"])
        self.assertNotIn("household_voltage_pu", r)

    def test_dst_day_length_and_transformer_constraint(self):
        profile = read_profiles(ROOT / "configs/lv12_learning_profiles_v1.json")
        profile["days"] = profile["days"][:1]
        profile["splits"] = {"development": [profile["days"][0]["id"]]}
        day = profile["days"][0]
        day["date"] = "2026-03-08"
        day["samples"] = day["samples"][:1]
        day["samples"][0]["timestamp"] = "2026-03-08T00:00:00-06:00"
        day["samples"][0]["duration_seconds"] = 23 * 3600
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "dst.json"
            p.write_text(json.dumps(profile))
            read_profiles(p)
            day["samples"][0]["duration_seconds"] = 24 * 3600
            p.write_text(json.dumps(profile))
            with self.assertRaises(ValueError):
                read_profiles(p)
        env = LV12Environment()
        env.reset("external", "line_to_line")
        env.solve(0.2, 1)
        available = AvailabilityProbe(env.pv_specs).measure(1)
        result = env.dispatch(fixed_q_actions(env, available, -1))
        self.assertTrue(result["success"])
        self.assertGreater(result["max_transformer_loading_pu"], 1.0)

    def test_csv_import_roundtrip(self):
        import csv, subprocess, sys

        source = read_profiles(ROOT / "configs/lv12_learning_profiles_v1.json")
        day = source["days"][0]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profiles.csv"
            out = Path(folder) / "manifest.json"
            fields = (
                ["timestamp", "duration_seconds", "split"]
                + [f"load_h{i}_kw" for i in range(1, 13)]
                + [f"irradiance_h{i}_kw_m2" for i in range(1, 13)]
            )
            with path.open("w", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                for sample in day["samples"]:
                    row = {
                        key: sample[key] for key in ("timestamp", "duration_seconds")
                    }
                    row["split"] = "development"
                    row.update(
                        {
                            f"load_h{i}_kw": sample["load_kw"][i - 1]
                            for i in range(1, 13)
                        }
                    )
                    row.update(
                        {
                            f"irradiance_h{i}_kw_m2": sample["irradiance_kw_m2"][i - 1]
                            for i in range(1, 13)
                        }
                    )
                    writer.writerow(row)
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts/import_lv12_profiles.py"),
                    str(path),
                    "--output",
                    str(out),
                    "--timezone",
                    "America/Chicago",
                    "--kind",
                    "synthetic",
                    "--source",
                    "Unit test fixture",
                ],
                check=True,
                capture_output=True,
            )
            loaded = read_profiles(out)
            self.assertEqual(loaded["days"][0]["samples"], day["samples"])
