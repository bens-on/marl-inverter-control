# OpenDSS adapter acceptance contract

Implement `FeederBackend` in `src/grid_controller/core.py`. The interface intentionally has no fake electrical implementation.

1. Compile a locally stored, versioned master DSS file. Reset all controls and loads between episodes. Record engine version, source hash, active topology, load model, and solver tolerances. Reject missing buses, duplicate PV IDs, and missing line ratings.
2. Map human-readable inverter IDs to exact DSS bus and PVSystem names. Configure nameplate kVA, DC power availability, active-power limit, reactive-power request, and inverter priority consistently. Disable conflicting automatic InvControl behavior when explicit actions control the same inverter.
3. `reset` establishes load/solar scaling, initial full-available-P/zero-Q setpoints, and a fresh solve. Validate finite, nonnegative load scaling and solar fraction in [0,1]. Preserve original load values so reset does not compound scaling.
4. `solve` validates the complete inverter action mapping, writes every action before solving once, checks convergence, and returns fresh voltages, branch loading, and losses. On failure return `converged=False`; do not read stale arrays. Obtain actual delivered terminal powers as additional diagnostics; engine sign conventions must be translated to the project's positive-injection convention.
5. `local_observation` exposes only local actor features. `global_state` exposes critic features in a fixed documented ordering. Fail if an observation is requested before a valid solve. For multiphase buses, specify whether voltage is per phase or a local aggregate; assess constraints on every energized phase.
6. Exclude de-energized nodes and neutral nodes deliberately, documenting the filter. Compute current loading using maximum energized-phase current / verified ampacity. Missing ampacities must fail validation or explicitly disable thermal claims, never be silently replaced with zero loading.
7. Save no-PV voltage profile, feeder losses, total P/Q balance, topology counts, and comparisons to the source case. Perturb Q at fixed P and confirm measured sign/direction at the local and remote buses. Test low irradiance, zero irradiance, rated P, nonconvergence, and constraint-saturating actions.

Future environment: expose a simultaneous-agent API, use true terminal vs time-limit truncation flags, and validate against the selected library's API tests. Keep this wrapper separate from the simulator and training algorithm.
