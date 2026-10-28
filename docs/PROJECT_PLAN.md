# Implementation plan

## How the feedback changes the proposal

The original DOCX and PDF contain the same proposal: one inverter, nine discrete reactive-power actions, and supervised imitation of exhaustive AC power-flow search. The feedback requests many PV controllers, reinforcement learning, a global reward, P/Q control, and a modified IEEE 33-bus feeder using OpenDSS/PyDSS. This plan follows that direction while retaining unity-power-factor and Volt–VAR comparisons, held-out operating conditions, a notebook demonstration, and a roughly 40-hour budget.

Three inverters are a manageable initial interpretation of “many”; expand only after proving the pipeline. Candidate buses 6, 18, and 33 and 500 kVA ratings are placeholders selected for a starting experiment, not values specified by the feedback. Verify bus labels against the actual model and run a placement/capacity sensitivity check. Do not silently equate human bus numbers with zero-based library indices.

“Current fault” is interpreted provisionally as thermal overload (current / ampacity), not short-circuit protection. Ask the instructor whether actual faults are required before extending scope. Preserve 0.95–1.05 pu as a study band. Retain quasi-static simulation; dynamic stability and hardware control are outside this foundation.

## Learning design

Use one actor per inverter, with parameter sharing as the first implementation choice. A shared actor receives local voltage magnitude, local available PV power divided by rating, previous dispatched P and Q divided by rating, and inverter identity. Only measurements available locally may enter the actor; feeder-wide voltages belong to training/evaluation instrumentation. Normalize observations using training data only and save the normalizer with the policy.

Use a centralized value network during training that sees all bus voltages, branch loading, available PV powers, previous setpoints, and exogenous load/solar state. Start with a small MAPPO-style actor-critic implementation or a verified maintained implementation with a genuine centralized critic. Ordinary independent PPO with a common reward alone does not establish CTDE. No trainer is implemented in this foundation.

The actor outputs a P fraction in [0,1] and Q fraction in [-1,1]. The core translates these into P <= min(P_available, S) and |Q| <= sqrt(S²-P²). Reducing P creates reactive headroom and incurs a curtailment penalty. Use a bounded distribution or preserve sampled/log-probability semantics through the action transform; do not clip PPO actions while computing probabilities for a different action.

At each timestep: observe the pre-action state, choose all inverter actions simultaneously, project them, apply them together, solve AC power flow, compute the shared reward, and then advance the exogenous profiles. Each inverter receives the same scalar reward. Start with deterministic profiles, then add reproducible variation. With independently reset operating points and no temporal coupling, describe the task as a cooperative contextual decision problem rather than claiming long-horizon benefits.

## Objective and metrics

The implemented provisional reward is minus 10 times mean squared voltage-band exceedance normalized by 0.05 pu, minus 10 times mean squared loading exceedance above 1 pu, minus curtailed/available active power. Log all three terms separately. Solver failure yields -100 and an explicit failure flag. Terminate failed transitions and never reuse stale result arrays. Revisit reward scale against observed ranges before training; a soft penalty does not guarantee feasibility.

Report voltage-violation fraction, maximum band exceedance, maximum branch loading, overload fraction, solver-failure fraction, losses in kW (or time-integrated kWh), curtailed energy fraction, and actor-only inference time. Use identical scenario IDs, limits, and simulator settings for all policies. Failed cases remain in the attempted-case denominator and are also reported separately; do not hide them by reporting only successful cases.

Compare full available P / zero Q, full available P / local Volt–VAR, and the learned policy. Apply the same capability and nighttime rules to all. A centralized search on a small action grid may be a diagnostic reference, but exhaustive joint search grows exponentially and is not an assumed full-scale oracle. A Volt–Watt-plus-Volt–VAR baseline is a useful extension because the learned controller can curtail P.

Reserve entire load/solar profile families and operating regions before training. Keep separate training, tuning, and final test manifests; avoid random adjacent-timestep splits. Add heavy-load/low-solar and light-load/high-solar stress cases. Fit scaling only on training data. Evaluate at least three seeds if the runtime budget permits; report spread and sample counts, not just the best run.

## Work budget and completion gates

1. **Feeder and environment, 8 hours.** Obtain a licensed 33-bus source, establish provenance, verify topology/units and base voltage profile, add three PV systems, confirm P/Q signs and limits, document ampacity assumptions. Gate: reproducible converged base solve and directional Q perturbation check.
2. **Control loop and baselines, 7 hours.** Implement backend, scenario manifests, simultaneous actions, shared reward, failure handling, and baseline runner. Gate: deterministic repeat runs; all metrics saved per scenario.
3. **CTDE training, 11 hours.** Implement local actor/central critic separation, rollout storage, bounded actions, checkpoints, and a tiny overfit experiment before scaling. Gate: verified local-only inference, reproducible checkpoint reload, and finite training diagnostics. Improvement is a hypothesis, not a required outcome.
4. **Evaluation, 7 hours.** Freeze policy and normalization, run held-out cases, compare seeds and baselines, inspect failure modes and reward sensitivity. Gate: complete results including unsuccessful cases and infeasible scenarios.
5. **Notebook and poster, 7 hours.** Load the trained checkpoint, add load/solar/manual P/Q controls, bus-voltage visualization and saved figures, export HTML with Quarto. Gate: restart-and-run notebook and static HTML with useful saved results; Python widgets need a live kernel for recomputation.

If time slips, reduce scenario count and network size before adding agents or algorithms. Keep a sound baseline study and explain incomplete learning results honestly.

## Decisions to settle first

- Confirm that the feedback author intended overload constraints rather than fault protection.
- Choose and verify the exact modified feeder, PV placement/rating, and branch ampacities. The original Baran–Wu case is a starting reference, not an already validated OpenDSS model.
- Decide whether PyDSS is specifically required. Start with OpenDSSDirect.py for a thin Python boundary; add PyDSS only if its project/profile management is needed.
- Choose nighttime VAR capability and active/reactive priority, then test actual delivered power rather than trusting commands.
- Select realistic time-series profiles or explicitly label synthetic profiles and their assumptions.

## References

Local sources: `../inverter_voltage_control_proposal.docx`, `../Controller_Proposal.pdf`, and `../proposal_feedback.rtf` (reviewed October 22, 2026).

- EPRI [PV inverter properties](https://opendss.epri.com/PVinverterproperties.html): inverter limits and low-power behavior.
- EPRI [power delivered to the circuit](https://opendss.epri.com/Powerdeliveredtothecircuit.html): active-power limits and reactive-power behavior.
- DSS-Extensions [PVSystem reference](https://dss-extensions.org/dss-format/PVSystem.html): model fields for the future adapter.
- Farama [PettingZoo](https://pettingzoo.farama.org/index.html): simultaneous-agent environment API; the current backend protocol is not a PettingZoo implementation.
- [On Centralized Critics in Multi-Agent Reinforcement Learning](https://arxiv.org/abs/2408.14597): CTDE assumptions and limits of centralized critics.
