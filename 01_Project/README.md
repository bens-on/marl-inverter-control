# Twelve-house PV inverter control

ECE469 final project · Alex Benson · Colorado State University

This project tests whether learned local P/Q control improves voltage regulation,
transformer loading, and solar utilization relative to conventional inverter controls
on an adapted twelve-house low-voltage feeder. It uses synthetic daily profiles,
OpenDSSDirect.py, and a shared PPO actor trained with a centralized critic.

**Finding:** all three trained seeds eliminated test-day voltage violations. Only
seed 470 also avoided transformer overloads; it curtailed 228.12 kWh versus
99.75 kWh for tuned combined control, which retained 1.5 hours of small voltage
violations. This is a safety–energy tradeoff, not overall learned superiority.

## Start here

- **Report:** `report/final_draft/report_draft.html` — self-contained report draft.
- **Executable report:** `notebooks/04_project_report.ipynb` — saved cell outputs,
  six figures and one table; reads frozen results and runs one validation-day replay.
- **Demonstration:** `python scripts/demo.py` — loads a selected model without training.
- **Demonstration guide:** `../00_Documentation/DEMONSTRATION.qmd` (rendered HTML alongside it).
- **Data provenance and units:** `data/README.md`.
- **Code walkthrough:** `../00_Documentation/CODE_GUIDE.md`.

## Environment setup

The verified study environment is recorded in `report/lv12_learning/study_summary.json`.
The final local verification environment is recorded in `report/verification.json`.
Use Python 3.11 or newer; exact published package versions may require a newer Python
release and platform-compatible wheels. The recorded study used Python 3.14.7.

```sh
cd ..  # from 01_Project to the repository root
python3 -m venv .venv
source .venv/bin/activate
cd 01_Project
python -m pip install -r requirements.txt
python -m pip install --no-deps -e .
python scripts/demo.py --verify-only
python scripts/demo.py
python -m unittest discover -s tests -q
jupyter lab notebooks/04_project_report.ipynb
```

OpenDSSDirect.py includes the simulation backend; no separate Windows OpenDSS GUI
is required. `requirements.txt` pins the direct dependencies; `requirements-lock.txt`
records the fuller Python environment, with no machine-specific repository URL.
The report and demonstration need no network after setup. Only load the supplied
trusted checkpoints under `report/lv12_learning/models/`.

## Build the report and submission

Install the separate [Quarto CLI](https://quarto.org/docs/get-started/).
The report builder executes the notebook with the current Python interpreter,
saves its outputs, then calls Quarto with `--no-execute` to embed those outputs.

```sh
python scripts/build_report.py
quarto render ../00_Documentation/DEMONSTRATION.qmd --to html
python scripts/build_submission.py
```

If Quarto is not on PATH, use `python scripts/build_report.py --quarto /path/to/quarto`.
Upload **two files**: `../02_Submission/report_draft.html` and
`../02_Submission/grid_controller_code.zip`. The ZIP contains the final project, data,
selected checkpoints, and saved report outputs. It excludes Git history, virtual
environments, caches, and submission copies. Review the draft in your own voice
and verify the AI disclosure before uploading. The poster is a separate deliverable.

## Code organization

- `src/grid_controller/lv12.py`: electrical feeder and capability-constrained dispatch.
- `lv12_availability.py`: available AC power probe.
- `lv12_control.py`: fixed Q and centralized reference search.
- `lv12_profiles.py`: complete-day validation, conventional replay, energy integration.
- `lv12_learning.py`: actor, critic, PPO/GAE, daily episodes, inference, training.
- `lv12_reference.py`: separate current-injection numerical check.
- `scripts/`: demonstration, report, packaging, and original training/evaluation entry points.
- `configs/`: final settings and 24 synthetic days (12 training / 4 validation / 8 final).
- `results/lv12_learning_v1/`: frozen raw final results and selection records.
- `report/lv12_learning/`: compact published results, verification, and three models.
- `tests/`: electrical, profile, learning, and submission checks for this study only.

The scientific source files retain their exact frozen bytes because the models and
results verify their hashes. Readability improvements are concentrated in the entry
points and code guide; no provenance check has been bypassed. Historical 33-bus
experiments, proposal documents, poster assets, and duplicate reports have been
removed from the working tree. Earlier committed work remains in Git history.

## Training and evaluation provenance

The original orchestration is `scripts/run_lv12_learning_study.py`. Its phases are
`baseline`, `train`, and `final`: tune conventional controls on validation, train
three seeds with validation checkpoint selection, freeze selections, then evaluate
the reserved final split once. Existing final results intentionally block retuning
and retraining. Do not delete the guard to continue tuning this consumed final set.

To reproduce the original experiment from scratch, use a separate copy, remove its
`results/lv12_learning_v1` directory, and run those three phases in order. This is
reproduction of an already inspected benchmark, not a new held-out claim. Any new
scientific comparison requires newly versioned data and fresh final days.
`make_lv12_learning_profiles.py` regenerates the original seeded analytic design
only if the manifest is absent. The original raw numerical cross-check can be
repeated with `python scripts/check_lv12_learning_reference.py`.

## Scope and access conditions

Nominal service is 240 V line-to-line; the study voltage band is 0.95–1.05 pu;
the supplied transformer is rated 75 kVA. Unknown line ampacities prevent full
feeder thermal-compliance claims. Profiles are generated, not measured; this is
not reproduction of the supplied manuscript's 24-hour experiment. The numerical
reference shares OpenDSS passive-network data and is not a second engine.

The supplied feeder is attributed to Tonkoski, Lopes, and El-Fouly (2011),
DOI [10.1109/TSTE.2010.2098483](https://doi.org/10.1109/TSTE.2010.2098483),
and was provided by Rachana for course use. See `data/README.md` for access limits.

OpenAI Codex assisted with code, debugging, analysis, and report drafting. The
author is responsible for verification and for explaining the submitted work.
