# Controlled synthetic study on the adapted 12-house feeder

## Research scope

The project now evaluates a documented adaptation of the supplied Tonkoski 12-house feeder using generated profiles. It does not require further supplier contact. It is not a reproduction of the Suvedi daily study, a measured-weather study, or an IEEE compliance assessment. The source DSS file remains unchanged; the working adapter explicitly monitors household line-to-line voltages and uses the previously documented numerical validation.

Question: can decentralized learned P/Q policies maintain the 0.95–1.05 pu voltage band and the supplied 75 kVA transformer limit while curtailing less solar energy than conventional controls?

Unknown conductor ratings prevent a claim of full feeder thermal compliance. Numerical consistency checks use exported OpenDSS network data; they do not independently establish the physical accuracy of every model parameter.

## Frozen data design

`configs/lv12_learning_profiles_v1.json` defines 24 complete synthetic days, with 48 half-hour intervals per day. Twelve days are used for training, four for validation, and eight for the final evaluation. All four families occur in each split: sunny, cloudy, high-demand, and uneven-household conditions. These are different whole-day realizations within specified distributions, not an unseen-family generalization experiment.

The generator seed is 20261123. Inputs vary daylight duration, solar scale, household PV availability, household demand, cloud timing/depth, and evening demand. The generator's limits and formulas are versioned. July dates identify synthetic episodes; they are not weather observations. Adjacent intervals never cross splits. No final electrical evaluation occurs before baseline selection and training finish.

Actual AC availability comes from the nominal-voltage PV probe. Energy totals integrate explicit interval durations. Failed/missing intervals stay visible and invalidate complete-day energy claims.

## Conventional controls and selection

Compare unity PF, the supplied-curve Volt–VAR, Volt–Watt and combined controls with explicit line-to-line monitoring, five constant-Q fractions (−1, −0.5, 0, +0.5, +1), and a tuned combined controller. The latter selects a shared curve-voltage shift from 0, −0.01, −0.02, −0.03 pu on validation only. This limited tuning is an experimental baseline, not an exhaustive optimum over local policies or a standards-compliance claim.

A single fixed-Q policy is selected on validation and held fixed across final days; the other constant settings are also reported. Selection ranks failed hours, voltage-or-transformer violation hours, violation severity integral, then curtailed energy. Numerical excess within 1e-6 pu tolerance is not counted as a violation. The same ranking selects learned checkpoints.

## Learning implementation

A shared local actor controls twelve inverters. Each actor sees only its household line-to-line voltage deviation scaled by 0.05 pu, available AC power and load scaled by inverter kVA, its own previous delivered P/Q, local clock sine/cosine, and inverter identity. Access to local load measurement is an explicit sensor assumption. Engineering scaling is fixed rather than fitted on test data.

The centralized critic sees all local observations plus transformer loading during training. It is not needed for inference. Actor calls map each household row independently; no other house's measurements are available to the actor.

The implementation uses episodic, per-agent clipped PPO with generalized advantage estimation and a centralized value baseline (MAPPO-style). A bounded action transform maps latent Gaussian samples to P fraction in [0,1] and Q fraction in [−1,1]. Capability projection respects each inverter's apparent-power and kvar limits. Stored latent samples are used for old/new likelihood ratios; the deterministic transform cancels in the ratio. The unused P component is masked from likelihood and entropy when no PV energy is available. The logged entropy is latent Gaussian entropy, not bounded-action entropy.

Each episode is one day. Before a decision, the new exogenous inputs are applied with previous inverter settings; the actor observes the resulting local voltage and its own previous delivered power. All agents then act simultaneously and the AC power flow is solved. The next observation therefore depends on the preceding action. This is quasi-static feedback over profiles, not a model of inverter transients, delays, ramp rates, or dynamic stability. Native controls settle through their control iterations; learned control makes one joint decision per interval.

The shared reward contains binary voltage/transformer violation penalties, squared normalized violation severity, curtailed fraction of available power, and a small penalty for unnecessary reactive effort. The last term distinguishes electrically different actions inside the voltage band. All controllers receive the same reward evaluation. Physical metrics, rather than reward alone, determine reported success. Soft penalties do not enforce safe actions; only inverter capability is projected exactly.

Actual settings, including weights, learning rates, clipping, entropy regularization, gamma, GAE lambda, seeds, and update budget are in `configs/lv12_learning_study_v1.json`.

## Progressive budget and reproducibility

A 240-update pilot was run for seeds 469, 470, and 471 using validation only. Two seeds reached zero validation violation hours but still curtailed substantially more than the tuned baseline; the third remained unsafe. The two improving curves motivated a bounded extension to 800 updates per seed without changing data, reward, architecture, or baseline search. Pilot settings and outputs are preserved separately. No final evaluation preceded that decision.

The extended runs start fresh with the same seeds. They are not optimizer-state resumes from the pilot. Each update samples two complete training days, uses four PPO epochs, and selects checkpoints every 20 updates on validation. The selected checkpoint can precede the last update. All seeds, including unsuccessful ones, are reported.

Checkpoints include feature/action contracts and hashes of the model, learning implementation, data and settings. A mismatching checkout or manifest is rejected. Checkpoints are inference artifacts; optimizer state is not saved for resume. The completed-seed cache only reuses matching inference checkpoints.

The runner writes a freeze record containing baseline and model hashes before permitting final evaluation. Final results cannot be silently overwritten. Once inspected, those final results cannot be reused for tuning; a future experiment needs a new version and untouched evaluation data.

## Failure handling and limitations

Power-flow failure, invalid delivery, or invalid AC-energy accounting receives an explicit failure penalty. No stale voltage array becomes an observation. A failed learned episode terminates; remaining daily intervals are marked unknown and counted in failed coverage. This conservative termination policy is disclosed because conventional replay can sometimes recover on a later interval. Full-day energy is withheld whenever coverage is incomplete.

Training records actor/critic losses, clip fraction, approximate KL, exploration scale, latent entropy, training failures and validation curves. Tests cover local-only actor execution, likelihood-ratio consistency, GAE terminal boundaries, daily history, checkpoint compatibility, complete-day splits, and the existing electrical/energy checks.

No comparison against independent local RL training is included in this initial budget. Consequently, any result is about this implemented CTDE controller versus conventional methods; it does not isolate the causal benefit of a centralized critic. Centralized optimizer results from the prior development audit are evidence of achievable control headroom, not learned performance or a globally optimal benchmark on these final days.

## Run sequence

```sh
.venv/bin/python -m unittest discover -s tests -q
.venv/bin/python scripts/run_lv12_learning_study.py baseline
.venv/bin/python scripts/run_lv12_learning_study.py train
.venv/bin/python scripts/run_lv12_learning_study.py final
.venv/bin/python scripts/build_lv12_learning_report.py
.venv/bin/python scripts/check_lv12_learning_reference.py
```

The existing manifests are frozen; generators refuse overwrite. The final command that evaluates data must only follow frozen selection. Detailed outputs are under results/lv12_learning_v1, selected models under models/lv12_learning_v1, and the presentation package under report/lv12_learning. The presentation package is generated only after final results exist.

A favorable outcome is an observed improvement under these limits. An equally reportable outcome is that a well-tuned local controller remains better, even when centralized search shows headroom. Neither outcome should be extrapolated to measured networks without additional evidence.

## Demonstration and presentation

Open `notebooks/03_lv12_synthetic_study.ipynb` to load a published checkpoint and replay the first validation day. Seed 469 is the default for a reproducible demonstration, not a claim that it is the best final controller. The notebook also displays the frozen evaluation of every seed. The executed HTML version is `report/lv12_learning/demonstration.html`.

The report preserves per-day metrics, validation curves, selected weights, pilot selection history, runtime package versions, and source hashes. `numerical_crosscheck.json` checks all valid learned and tuned-local final operating points using the separate current-injection solver with shared OpenDSS network data. This checks numerical consistency, not independent feeder provenance or a second simulation engine. Original pilot raw files remain local under `models/lv12_learning_pilot240` and `results/lv12_learning_pilot240`; their original freeze paths record the location before archival, while the compact pilot validation history is published in `study_summary.json`.

## Completed evaluation and next research boundary

The final evaluation ran 192 hours per controller. Seed 470 had no voltage or transformer violations and curtailed 228.12 kWh. Seeds 469 and 471 eliminated voltage violations but exceeded the transformer rating for 2.0 and 3.5 hours, respectively. Tuned combined local control curtailed 99.75 kWh with 1.5 hours of voltage violations, with maximum voltage excess 0.0002465 pu. No seed achieved both fewer violations and less curtailment than that tuned baseline.

All 1,536 final learned/tuned-local operating points passed the separate numerical voltage cross-check; maximum disagreement was 1.30e-10 pu. Each training seed completed 76,800 joint decision steps without a failed training transition. The implementation passes 49 tests; the saved-model notebook was executed to HTML.

For the presentation, emphasize the demonstrated safety–energy tradeoff and seed sensitivity, not MARL superiority. A future iteration should investigate transformer-safe execution and whether local observations provide sufficient information, then compare against independent local learning. Those would change the experiment and require a new version, fresh final days, and comparable conventional baselines. The present final days must not become a new tuning target. Unknown line ratings, synthetic profiles, and lack of physical dynamics remain explicit scope limits.
