# IEEE 33-bus implementation closeout

Recorded November 23, 2026. Status: preliminary method checkpoint, not a validated final release. This document supersedes stronger feasibility and coordination claims in earlier reports.

## What was completed

A balanced OpenDSS version of the Baran–Wu 33-bus feeder was checked against an independent power-flow solver. Single-inverter experiments checked P/Q signs and capability. Three 400 kW PV systems with 500 kVA inverters at buses 6, 18, and 33 supported a shared local actor and centralized critic. Training was one-step policy gradient, not MAPPO or a temporal control study.

The experiment used separate training, validation, core, stress, and reserved-final scenario sets. Seeds 469, 470, and 471 used validation checkpoint selection. Diagnostic studies examined placement/capacity sensitivity, learned actions, and bounded centralized search. A notebook loads a legacy trained policy; exported HTML and a poster exist. Provisional current-loading measurements were added, but remain affected by the bug below.

## Results reached

On 36 core synthetic snapshots, unity power factor violated the voltage band in 31 cases (86.1%). Volt–VAR and each learned seed violated it in 9 cases (25%). All evaluations reported zero failed power-flow solves. Learned policies curtailed approximately 0.19–0.45% of available solar versus effectively zero for Volt–VAR. Learned core losses were approximately 85.43–85.49 kW versus 86.48 kW for Volt–VAR: there was a small loss difference, not an improvement in voltage-compliance rate.

On 24 heavy-load stress snapshots every evaluated controller violated the band. Volt–VAR reduced mean worst voltage exceedance from approximately 0.05474 pu under unity PF to 0.03070 pu; learned seeds achieved approximately 0.03076–0.03115 pu. These are snapshot statistics, not time-weighted energy results or evidence of real-grid performance.

The 120-case coordination audit accepted no witness collection. Its 117 `constant_ok` records used a 0.005-pu screening margin: 12 still had positive exceedance above the strict voltage band. The three `search_infeasible` labels mean bounded search found no feasible solution; they are not infeasibility certificates. Early exits prevented full Volt–VAR/search comparisons in many cases. Neither universal equivalence of local and centralized control nor physical impossibility of correction was established.

The defensible result is that this implemented learning method did not improve voltage-compliance rate over Volt–VAR in the evaluated core/stress snapshots. The 48 reserved-final points remain reserved according to the existing experiment workflow; this closeout does not evaluate them.

## Known issues retained at this checkpoint

1. Thermal initialization redirects the shared OpenDSS engine to the no-PV base circuit on its first call. Reported voltage and delivered power can belong to the requested scenario while current and losses belong to the base case. Fix before reuse and regenerate affected outputs. Existing passing tests do not detect this state contamination.
2. Current limits are assumed, not equipment ampacities: all lines receive 1.5 times the largest base-case current. They were not part of training and do not establish thermal compliance or fault protection.
3. The three experiment checkpoints fail the current strict implementation hash because marl.py changed. The notebook uses a different legacy checkpoint. Preserve provenance rather than silently bypassing compatibility checks.
4. The poster omits fixed-Q and centralized-search comparisons, curtailment, and seed variation. Historical report titles/text can overstate the findings; treat them as development artifacts.
5. The audit threshold and best-found search limitations require correction before its conclusions are reused.
6. Models and raw results are ignored by Git. A compact evidence snapshot is retained beside this document; original checkpoints still require a separate reproducibility package.

## What carries forward

Reuse action-capability checks, delivered-power verification, scenario manifests, validation-only checkpoint selection, per-case reporting, and independent verification principles. Generalize fixed bus IDs, ratings, agent counts, phase measurements, and observation dimensions. Train new policies for the LV feeder. Do not treat the balanced reference solver as validation of an unbalanced LV model.

The new direction follows the professor's recommendation and Rachana's resource response: reproduce the supplied 12-house model and its native inverter controls before pursuing learning. Success is a reliable comparison with meaningful voltage/curtailment tradeoffs, not a guaranteed MARL win.

## Evidence and repository checkpoint

`IEEE33_Evidence_Snapshot.json` retains the saved multi-seed summaries, audit classifications, borderline-case count, and source-file SHA-256 hashes. It is a snapshot of existing results, not a new evaluation. Earlier source commit: 1d9a993. The accompanying checkpoint commit preserves staged notebook/thermal/report work and the proposal/check-in organization. The redundant generated output/documents copy is left outside the checkpoint.
