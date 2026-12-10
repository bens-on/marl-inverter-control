"""Load a frozen actor and replay one validation day, without training.

Run from any directory: python /path/to/project/scripts/demo.py
The final test set is never replayed or used to choose this demonstration.
"""

import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "results/.matplotlib"))

import torch

from grid_controller.lv12_learning import contract, evaluate, load_policy, sha256
from grid_controller.lv12_profiles import read_profiles


def load_study():
    """Verify original source, inputs, checkpoints, and numerical-check linkage."""
    summary = json.loads((ROOT / "report/lv12_learning/study_summary.json").read_text())
    settings_path = ROOT / "configs/lv12_learning_study_v1.json"
    settings = json.loads(settings_path.read_text())
    profile_path = ROOT / settings["profile_manifest"]
    manifest = read_profiles(profile_path)
    expected = contract(profile_path, settings_path)
    if expected != summary["contract"]:
        raise ValueError(
            "Frozen source or data changed; do not bypass model compatibility checks."
        )
    for relative, digest in summary["source_sha256"].items():
        if sha256(ROOT / relative) != digest:
            raise ValueError(f"Frozen source changed: {relative}")
    for original, digest in summary["freeze"]["checkpoints"].items():
        published = ROOT / "report/lv12_learning/models" / Path(original).name
        if sha256(published) != digest:
            raise ValueError(f"Checkpoint changed: {published.name}")
    checks = json.loads(
        (ROOT / "report/lv12_learning/numerical_crosscheck.json").read_text()
    )
    if (
        not checks["passed"]
        or checks["final_result_sha256"] != summary["full_result_sha256"]
    ):
        raise ValueError("Numerical verification does not match the saved study.")
    return summary, settings, manifest, expected


def run_demo(seed=469):
    """Return an actual AC replay of the predeclared first validation day."""
    _, settings, manifest, expected = load_study()
    checkpoint_path = ROOT / f"report/lv12_learning/models/seed_{seed}.pt"
    actor, checkpoint = load_policy(checkpoint_path, expected)
    day_id = manifest["splits"]["validation"][0]
    day = next(day for day in manifest["days"] if day["id"] == day_id)
    torch.set_num_threads(1)
    run = evaluate(actor, [day], settings["reward"])[0]
    if not run["summary"]["complete"]:
        raise RuntimeError(
            "Demonstration has incomplete electrical coverage; inspect the simulator."
        )
    return checkpoint, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, choices=(469, 470, 471), default=469)
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Check frozen artifacts without a replay.",
    )
    args = parser.parse_args()
    if args.verify_only:
        load_study()
        print(
            "Frozen source, inputs, three checkpoints, and numerical-check linkage verified."
        )
        return
    checkpoint, run = run_demo(args.seed)
    print("Saved-model demonstration — validation data, not a new final evaluation")
    print(
        f"Seed: {args.seed}; selected update: {checkpoint['metadata']['selected_update']}"
    )
    print(f"Day: {run['day_id']}; intervals: {len(run['rows'])}")
    fields = (
        "attempted_hours",
        "failed_hours",
        "violation_hours",
        "overload_hours",
        "curtailed_kwh",
    )
    print(json.dumps({key: run["summary"][key] for key in fields}, indent=2))


if __name__ == "__main__":
    main()
