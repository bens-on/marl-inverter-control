# Synthetic 12-house study: presentation results

This is a controlled synthetic study of the documented feeder adaptation, not reproduction of the supplied paper or a measured-data result.

## Frozen evaluation

12 training days, 4 validation days, 8 final days; four scenario families appear in every split. Selection uses validation only. The final set has now been consumed and must not be reused for tuning.

Tuned local combined control: 0.00 failed hours, 1.50 violation hours, 99.75 kWh curtailed across 192 hours.

## Learned policies

- Seed 469, checkpoint update 400: 0.00 failed hours, 2.00 violation hours, voltage violation hours 0.00, transformer overload hours 2.00, curtailed energy 172.58 kWh.

- Seed 470, checkpoint update 240: 0.00 failed hours, 0.00 violation hours, voltage violation hours 0.00, transformer overload hours 0.00, curtailed energy 228.12 kWh.

- Seed 471, checkpoint update 600: 0.00 failed hours, 3.50 violation hours, voltage violation hours 0.00, transformer overload hours 3.50, curtailed energy 160.71 kWh.

## Interpretation

No learned seed achieved both zero failed/violation hours and lower curtailment than tuned local control on these final days. This experiment does not establish an overall learned-control advantage.

All three learned policies eliminated voltage violations on the final days. Seed 470 also avoided transformer overloads, at higher curtailment than tuned local control. Seeds 469 and 471 incurred transformer overloads. Tuned local control retained 1.5 hours of small voltage violations (maximum excess 0.0002465 pu). These are safety–energy tradeoffs, not evidence of an across-the-board winner.

The study demonstrates an end-to-end, reproducible twelve-agent control evaluation with realistic electrical constraints and honest negative outcomes. Earlier centralized-search headroom is not evidence that this trained policy captured it. No claim of learned coordination superiority or measured-network generalization follows from action diversity.

Compare safety and energy together; energy totals are unknown if any daily coverage failed. Different action outputs do not by themselves demonstrate useful coordination.

## Artifacts

- final_comparison.png: final conventional and learned results.
- learning_curves.png: validation progress, with unsafe curtailment checkpoints omitted from the energy panel.
- study_summary.json: day-level metrics, seed diagnostics, provenance, and frozen hashes.
- models/: the three validation-selected inference checkpoints.
- numerical_crosscheck.json: numerical consistency checks of final learned and tuned-local operating points (shared network data, not a second engine).
- demonstration.html: executed saved-model notebook with validation-day replay and final figures.

See ../../docs/LV12_SYNTHETIC_STUDY.md for algorithm, feedback timing, reward, failure policy, scope, and reproducibility commands.
