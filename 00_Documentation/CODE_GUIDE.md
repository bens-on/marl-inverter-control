# Final code walkthrough

Read the files below in order. The report notebook is the analysis entry point;
`scripts/demo.py` is the shortest runnable route through model inference.

## 1. Verify and load — scripts/demo.py

`load_study()` reads the saved summary and inputs, verifies the source/input
contract and all three checkpoint checksums, and checks the numerical-report
linkage. `run_demo()` selects the first validation day and loads the requested
seed. The default seed 469 was declared before final interpretation; it is not
chosen to showcase the safest test outcome. The CLI never trains or evaluates
reserved-final days. All paths are relative to the project, not the author's laptop.

## 2. Electrical operating point — src/grid_controller/lv12.py

`LV12Environment.reset()` creates an isolated OpenDSS context, disables competing
native controls when external actions are used, and configures explicit line-to-line
monitoring. `solve()` applies load and irradiance. `dispatch()` maps normalized
P/Q actions to each inverter's capability and solves the feeder. `measure()` returns
voltage, delivered P/Q, losses, transformer loading, and convergence information.
Positive P and Q mean injection; negative Q means absorption. Power units are
kW/kvar/kVA, voltage and loading are per-unit. Invalid solves cannot masquerade
as valid voltages.

## 3. Energy accounting — lv12_availability.py and lv12_profiles.py

`AvailabilityProbe.measure()` estimates available AC generation using a separate
nominal-voltage PV context. `read_profiles()` checks household ordering, timezone,
nonnegative inputs, disjoint day splits, and complete-day coverage.
`replay_day()` runs conventional control. `summarize()` multiplies each power by
its interval duration in hours. Violation duration counts an interval once even
if multiple houses violate; the union metric avoids double-counting simultaneous
voltage and transformer violations. Failed coverage makes full-period energy unknown.

## 4. Learned controller — lv12_learning.py

`Actor` maps 19 local features through two 64-unit tanh layers to two latent actions.
A sigmoid gives P utilization in [0, 1]; tanh gives Q fraction in [-1, 1]. Shared
weights are evaluated separately for each house; remote observations do not enter
an individual actor call. Household identity allows different responses.

`Critic` sees 12 × 19 local features plus transformer loading (229 inputs), with
96- and 64-unit hidden layers. It predicts a scalar value during training only.

`DayEpisode.observe()` applies current inputs with preceding inverter settings,
then constructs local observations and the training state. `step()` dispatches all
12 actions and records measured outcomes. `reward_terms()` penalizes voltage and
transformer exceedance, curtailment, and normalized reactive effort. These are soft
network penalties; only individual capability is enforced by action mapping.

`gae()` computes advantages without crossing terminal day boundaries.
`clipped_loss()` applies PPO clipping to each agent's likelihood ratio with shared
advantages. `train()` samples training days, updates actor and critic, and selects
checkpoints on validation. `evaluate()` uses deterministic actor means, with no
critic or optimizer. Failures terminate normal operation and mark remaining coverage
unknown. `load_policy()` rejects incompatible source/data contracts.

## 5. Baselines, selection, and numerical checks

`lv12_control.py` defines Q-priority fixed-Q actions and bounded centralized search.
The search is a best-found reference, not a proof of global optimality.
`scripts/run_lv12_learning_study.py` orchestrates validation-only baseline selection,
training, a frozen-selection record, and one final evaluation. It refuses to overwrite
final results. `lv12_reference.py` supplies the separate current-injection solver;
`scripts/check_lv12_learning_reference.py` compares saved operating points.

## 6. Report and delivery

`notebooks/04_project_report.ipynb` explains the study and calls small helpers.
`scripts/lv12_report_helpers.py` produces six figures and the full comparison table
from saved inputs/results. `build_report.py` executes once and renders with Quarto;
`build_submission.py` produces the self-contained HTML copy and clean code ZIP.
The notebook does not retrain or repeat final evaluation.

## Why some scientific files retain compact formatting

The published model contract includes exact scientific source hashes. Those files
are frozen evidence, not unfinished refactors. Formatting them would invalidate
checkpoint compatibility even if behavior were unchanged. The final cleanup removes
unused experiments and provides this reading order without rewriting that evidence.
Changes to learning or electrical logic belong in a newly versioned study.
