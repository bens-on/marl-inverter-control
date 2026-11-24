# Presentation notes: current LV experiment

This is an engineering reference study on the supplied 12-house feeder. No new MARL result is claimed. The daily inputs below are explicitly synthetic; supplier confirmation and the actual published-study profile arrays remain pending.

## 1. Why pivot?

The earlier 33-bus experiment's learned policies did not improve voltage-compliance rate over Volt–VAR on the examined snapshots. The professor recommended a residential LV feeder with published PV-overvoltage studies. We imported the supplied model unchanged and built a new twelve-inverter adapter.

## 2. Trust the measurement before training

Measure 240 V household voltage as the difference between the two connected conductor phasors. Retain the supplied controls as an audit variant, and separately test explicit line-to-line monitoring. Show the shared-model independent numerical check, tolerance sweep, and unresolved failures. A passing numerical check does not replace supplier model confirmation.

The 75 kVA transformer limit is enforced. Line ampacities are unknown. We report failed simulations and never substitute stale measurements for a solved result.

## 3. Show the voltage/energy/thermal tradeoff

Use daily_comparison.png and daily_traces.png. These figures cover one synthetic development day with 712.05 kWh nominal available AC energy. Static-equilibrium solves use half-hour held inputs; this is not a dynamic stability study.

Fixed full Q absorption meets voltage limits but overloads the transformer for 4.5 hours. A locally tuned combined controller meets both limits and curtails 45.29 kWh. The constrained centralized reference meets both limits with 9.46 kWh curtailed. Its losses are higher (30.14 vs 24.54 kWh), illustrating an objective tradeoff.

Keep failed positive-Q cases in the underlying results; their full-day energy cannot be stated because 4.5 hours are invalid. The main figure contains controllers with complete energy accounting, not an assertion that every attempted controller converged.

## 4. Establish room for heterogeneous decisions

Use reference_headroom.png. Both common-P/Q and per-inverter search find feasible actions on all four development snapshots. The per-inverter reference uses less curtailment in three of them, most clearly in the uneven-household and light-load cases. These are best-found search results, not global optima or learned coordination.

## 5. State the remaining work clearly

Obtain Rachana's monitoring confirmation and actual arrays; rerun the same validated evaluation with those profiles; then train new CTDE policies and compare multiple seeds against the frozen local and fixed-action baselines. The current result motivates that next experiment. It does not predict that MARL will win or establish generalization beyond these development inputs.

Reproduction commands, validation details, and source citations are in ../../docs/LV12_VALIDATION_AND_REPLAY.md. The exact result/input/code hashes and package versions are in evidence_summary.json. The reserved synthetic final day has not been evaluated.
