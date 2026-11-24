# Grid Controller

## Current status — iteration 2

The current study uses the supplied 12-house LV feeder with a documented line-to-line monitoring adaptation and **controlled synthetic profiles**. Further supplier contact is not a dependency. It includes complete-day replay, available-AC energy accounting, transformer constraints, tuned conventional controls, and a twelve-agent local policy trained with a centralized critic across three seeds.

Read [the study design and limitations](docs/LV12_SYNTHETIC_STUDY.md), [the frozen evaluation results](report/lv12_learning/RESULTS.md), and [the saved-model demonstration notebook](notebooks/03_lv12_synthetic_study.ipynb). The rendered demonstration is in `report/lv12_learning/demonstration.html`. Presentation figures, day-level metrics, and three selected checkpoints are in `report/lv12_learning`.

This is not a reproduction of the supplied paper's 24-hour experiment: its input arrays are unavailable. Unknown line ampacities also prevent full feeder thermal-compliance claims. The [earlier validation and replay audit](docs/LV12_VALIDATION_AND_REPLAY.md) documents numerical checks and remaining extreme-case failures; supplier-confirmation items there are historical and are not prerequisites for this explicitly adapted synthetic study.

```sh
.venv/bin/python scripts/run_lv12_baselines.py
.venv/bin/python -m unittest tests.test_lv12 -v
```

The [33-bus closeout](Project%20Status/03_Pivot/IEEE33_Closeout.md) preserves the preliminary study. Its thermal-state bug is now fixed, but old reports/checkpoints remain historical. The [iteration plan](Project%20Status/03_Pivot/LV_Iteration_2_Plan.md) records the original sequence; its attachment-pending status has been superseded by the implementation status above. The sections below describe earlier development stages.

A research starting point for cooperative control of several PV inverters on a modified 33-bus distribution feeder. The revised question is: **Can decentralized inverter policies trained with a shared feeder-wide objective reduce voltage violations without excessive PV curtailment or branch overloads?**

The October 18 proposal and `proposal_feedback.rtf` are retained unchanged in this directory. The feedback takes precedence for the working design: multi-agent reinforcement learning, centralized training with decentralized execution (CTDE), joint P/Q control, and an OpenDSS-based feeder. A balanced no-PV OpenDSS feeder is now implemented and checked against an independent power-flow calculation. That initial foundation did not include a trained policy; selected twelve-house policies are now supplied in the current study package.

## Earlier foundation workflow (historical)

1. Read [the implementation plan](docs/PROJECT_PLAN.md), particularly the assumptions and first milestone.
2. Run the dependency-free engineering checks from the project root:
   ```sh
   PYTHONPATH=src python3 -m unittest discover -s tests -v
   ```
3. Create a research environment when ready:
   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -e '.[research]'
   jupyter lab notebooks/01_foundation.ipynb
   ```
   Research dependencies are intentionally not version-pinned before an integration smoke test. After validating your environment, capture `python -m pip freeze > requirements-lock.txt` and record the Python and OpenDSS engine versions. Quarto is a separate optional installation for the final report.
4. Follow [the feeder walkthrough](docs/FEEDER_WALKTHROUGH.md) to regenerate the DSS files and repeat the base-case checks. The full RL backend adapter remains future work.

## What is ready

- `src/grid_controller/core.py`: feasible P/Q projection, global reward components, Volt–VAR baseline, and simulator interface.
- `tests/test_core.py`: capability, invalid-input, baseline-direction, reward, and failed-solve checks.
- `configs/study.json`: explicitly provisional starting parameters, not an authoritative feeder configuration. These are planning settings; the core does not automatically load this file.
- `notebooks/01_foundation.ipynb`: runnable constraint/reward walkthrough and experiment checklist.
- `docs/PROJECT_PLAN.md`: revised scope, CTDE design, staged work, and evaluation protocol.
- `data/feeders/README.md`: required model provenance and validation evidence.

Positive P and Q represent injection into the feeder. Power is in kW/kvar/kVA; voltage and loading are per-unit. The baseline curve and reward are study choices, not a grid-code compliance claim. Nighttime VAR availability remains a feeder-model decision; the mathematical capability function alone does not encode inverter cut-in/cut-out behavior.

The next concrete milestone is adding one manually controlled PV inverter and checking its P/Q signs and voltage response. Expand to multiple inverters before training.

## Single-inverter experiment

After verifying the base feeder, follow [the single-inverter walkthrough](docs/SINGLE_INVERTER_WALKTHROUGH.md). Run `python scripts/check_single_inverter.py` to compare -200, 0, and +200 kvar at fixed 400 kW on bus 18. The script checks delivered power, voltage response, capability, and agreement with the independent reference. The separate `SinglePV.dss` leaves the base model intact.

## Three-agent learning prototype

See [the CTDE walkthrough](docs/MARL_START.md) for training, held-out evaluation, checkpoints, and the interactive `02_three_agents.ipynb` notebook. This is a working one-step centralized-baseline policy-gradient experiment; temporal control and a full research evaluation remain future work.

## Reproducible learning evaluation

Use `python scripts/run_experiment.py --updates 200` for the [versioned scenario and multi-seed workflow](docs/EXPERIMENT_V1.md). It selects checkpoints using validation only, compares core and stress scenarios separately, and retains an unused final scenario set. The earlier trained policy is preserved.
