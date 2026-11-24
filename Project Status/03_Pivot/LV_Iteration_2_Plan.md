# Iteration 2: supplied 12-house OpenDSS benchmark

Date: November 23, 2026. Status: implementation plan; attachment inspection pending. This updates the November 18 pivot plan without rewriting its historical record.

## New information and objective

Rachana reports supplying 12housenew.dss, Tonkoski et al. (2011), Suvedi et al. (2025), and IEEE Std 1547-2018. She states that Volt–VAR and Volt–Watt settings are already defined in the DSS file and recommends py_dss_interface as a Python interface. Cite Tonkoski et al. (2011) for the network. Her description identifies Suvedi et al. (2025) as the closest 24-hour PV-profile comparison.

Only the response text was available during planning. No matching attachments were located in the project, Desktop, or Downloads. Exact paper title/DOI for Suvedi et al. (2025), feeder configuration, profiles, curves, ratings, and dependencies remain unverified. The response is not proof that load/PV data files are included. Obtain/save the actual attachments before completing model-specific implementation.

Research question: can a learned decentralized P/Q controller maintain acceptable household voltages while reducing curtailed PV energy relative to the supplied and fairly tuned local controls?

## Ordered implementation tasks

### 1. Ingest and inspect the original resources

Save the original DSS file unchanged under data/feeders/lv12/source and record supplier, receipt provenance, SHA-256, simulator requirements, and citation. Retain papers privately unless redistribution is permitted. Inspect every Redirect/Compile path, external LoadShape/CSV dependency, line/transformer definition, phase/neutral connection, voltage base, load model, PV rating, XYCurve, InvControl, and solve command. List missing files explicitly.

Read the supplied papers. Extract reference scenarios, profile resolution, control curves, voltage criteria, and reported outputs. Check the actual Section 5.3/5.4 text supplied rather than assuming settings or claiming IEEE compliance merely from the section references. Record the applicable category, mode, capability, and operator settings where relevant.

Deliverable: source manifest and model inventory. Gate: all required model dependencies resolve, or omissions are documented and obtained.

### 2. Reproduce the supplied baseline unchanged

Run the original DSS controls first. Record engine/interface version, initialization, control mode, step size, iteration limits, and reference outputs. Inspect whether the file runs a snapshot or time series automatically.

Evaluate py_dss_interface compatibility with the current macOS/Python environment in an isolated smoke test. The existing project already uses OpenDSSDirect; retain it if it loads the same model with equivalent results and py_dss_interface introduces unsupported platform requirements. If the reference requires Windows or another engine build, document and resolve that constraint before migration. Changing a Python wrapper is not itself a research improvement.

Compare reproduced voltage, P/Q, losses, and curtailment with the supplied reference where available. Preserve unbalanced phase/neutral modeling and measure phase extremes. Use reference outputs or another suitable solver for independent checks; do not reuse the balanced 33-bus verifier blindly.

Deliverable: untouched-source run and reproducibility log. Gate: repeatable converged operation and documented agreement or explained differences.

### 3. Build an isolated LV environment

Fix shared-solver state contamination before adding thermal metrics. Test first and repeated measurements against the same circuit. Read inverter count/IDs/ratings from configuration, with one agent per actual controllable PV system. Confirm power signs, delivered setpoints, capability priority, low-power behavior, and legitimate equipment limits.

Implement explicit controller ownership. Native-baseline mode uses the supplied InvControl configuration. External-policy mode disables only controls that would overwrite the policy's P/Q setpoints; retain other equipment behavior consistently. Log active controls and verify no hidden automatic controller overrides actions. Never run competing native and learned setpoint controllers unknowingly.

Define reset, observation, simultaneous action, solve, reward, and profile-advance ordering. Keep solver/control nonconvergence distinct from voltage violations. Regression checks must cover reset independence, phase voltages, control ownership, and deterministic repeat runs.

Deliverable: configuration-driven adapter and smoke tests. Gate: each controller actually delivers its intended actions under the same physical limits.

### 4. Reproduce a 24-hour conventional-control comparison

Use the provided profile data if available; otherwise request the profiles used by Suvedi et al. (2025). Do not describe generated substitutes as paper reproduction or measured data. Confirm household demand as well as PV availability, timestamp units, and load voltage dependence.

Compare unity PF, fixed-Q policies, native Volt–VAR, native Volt–Watt, and native combined control where supported. Preserve the supplied curves as a reproduction baseline and label any validation-tuned variants separately. Include full available P and actual curtailed energy, not just requested P.

Check timestep sensitivity and control-loop convergence. Distinguish inner steady-state iterations from physical time advancement. Use the oscillation-prevention literature if needed; avoid claiming a learning improvement caused by a poorly converged droop baseline.

Deliverable: one reproducible day with voltage and P/Q traces, curtailed kWh, losses, and convergence records. Gate: baseline behavior is physically plausible and stable under reasonable numerical refinements.

### 5. Establish reference headroom and freeze an evaluation protocol

Apply bounded centralized P/Q optimization to representative snapshots/days with the same capabilities and operating assumptions. Seed from baselines, report failures, and re-solve selected actions. Call results best-found references; do not claim global optimality or certified infeasibility.

Use strict voltage feasibility with a declared solver-consistent tolerance (initial target 1e-6 pu beyond the study band); separate any screening margin. A useful opportunity can be fewer violations or less curtailed energy at equivalent compliance. It need not require every conventional controller to fail. Compare against one fixed policy across conditions, not an oracle choosing a different constant per case.

Split whole days/profile families before tuning. If only one daily profile is supplied, use it for reproduction and development; obtain additional days or explicitly labeled synthetic variants before claiming generalization. Reserve final cases. Define primary metrics, meaningful improvement thresholds, and budgets before training.

Deliverable: baseline/reference gap report and frozen training/validation/test manifest. Gate: a documented reason to expect useful learning headroom; otherwise keep a bounded comparison and discuss scope with the professor.

### 6. Train and compare the next controller

Train new weights with normalized local observations and centralized training information. Use a tested CTDE/MAPPO implementation after environment validation, with at least three seeds if runtime permits. Verify local-only execution, correct transformed-action probabilities, advantage/termination handling, and checkpoint restoration. Checkpoint identity includes feeder, profiles, action semantics, controller ownership, normalizer, and software versions.

Penalize voltage violations and curtailed energy; include overload penalties only with justified ratings. Any loss/reactive-effort/fairness objective must be declared and compared consistently. Soft penalties do not guarantee feasibility. Include independent local training if claiming a benefit specifically from centralized training/coordination. Time-series inputs alone do not establish long-horizon advantages.

Deliverable: validation-selected policies and learning diagnostics. Gate: all evaluated controllers use frozen, traceable settings and the same scenarios.

### 7. Evaluate once and publish a reproducible project package

Report paired day-level outcomes and seed variability: voltage violation duration/severity, curtailed kWh and fraction, losses, per-house curtailment, equipment loading where supported, solver/control failures, and inference cost. Do not treat adjacent timesteps as independent samples. Document limitations and unsuccessful cases.

Build the notebook, HTML, and poster from one result bundle with identified checkpoints. Cite Tonkoski et al. (2011) for the feeder and the verified Suvedi et al. (2025) citation for the comparison. Package permitted inputs or retrieval instructions. Keep the IEEE33 closeout as the preliminary study motivating the pivot.

## Immediate milestone and dependency

Next milestone: inspect 12housenew.dss and reproduce its native Volt–VAR/Volt–Watt behavior over the supplied 24-hour setup. Model contents cannot be asserted until the attachments are available. No new training is part of this planning checkpoint.

Proceed through ingestion, baseline reproduction, environment isolation, and headroom assessment before allocating substantial training time. The November 18 estimate of roughly 40 working hours remains provisional; re-estimate after inspecting file dependencies and measuring run time. Prefer one validated network over simultaneous implementations of the larger alternative.
