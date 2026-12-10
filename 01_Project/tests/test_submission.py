"""Validate the handoff paths, frozen evidence, and failure handling."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from demo import load_study, run_demo


class SubmissionTests(unittest.TestCase):
    def test_published_artifacts_match_actual_raw_result(self):
        import hashlib

        summary, _, manifest, _ = load_study()
        raw = ROOT / "results/lv12_learning_v1/final_evaluation.json"
        self.assertEqual(
            hashlib.sha256(raw.read_bytes()).hexdigest(), summary["full_result_sha256"]
        )
        result = json.loads(raw.read_text())
        self.assertEqual(result["summaries"], summary["summaries"])
        self.assertEqual(result["final_day_ids"], manifest["splits"]["reserved_final"])

    def test_demo_cannot_silently_present_incomplete_coverage(self):
        failed = [{"summary": {"complete": False}}]
        with patch("demo.evaluate", return_value=failed):
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                run_demo()

    def test_package_missing_required_files_fails(self):
        from build_submission import submission_files

        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(FileNotFoundError):
                submission_files(Path(folder))


if __name__ == "__main__":
    unittest.main()
