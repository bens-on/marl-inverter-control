# Pivot plan: multi-inverter control on a residential low-voltage feeder

Date: November 18, 2026
Status: proposed execution plan following professor feedback; model acquisition is pending.

## Decision and revised research question

Use the professor's 12-house low-voltage (LV) benchmark as the primary next experiment. Obtain the research-group version from Rachana Subedi, with the professor copied on the request. Retain the suggested larger network as a fallback or later generalization experiment, not a simultaneous second implementation.

Revised question: Can decentralized inverter policies trained with a feeder-wide objective maintain acceptable residential voltages while curtailing less PV energy than well-tuned local Volt–VAR and combined Volt–VAR/Volt–Watt control?

The primary opportunity is better P/Q allocation and lower energy curtailment at comparable voltage compliance. Fewer voltage violations is also valuable. Loss reduction, household curtailment distribution, and controller convergence are secondary outcomes. We will not require conventional controllers to fail completely before recognizing a useful improvement.

The hope for better results rests on using a published PV-overvoltage benchmark with household-level operating diversity and meaningful active/reactive power tradeoffs. More buses alone do not establish a need for coordination. Learning superiority remains a hypothesis.

## What the literature changes

The 2011 paper associated with IEEE document 5664808 studies coordinated active-power curtailment. Its author-affiliated publication record notes a tradeoff between sharing curtailment across households and minimizing total curtailed power [1]. We will report both aggregate and household-level outcomes rather than treating fairness as free.

The 2020 study explicitly uses a 12-house LV network. Its abstract reports that reactive-power methods reduced curtailment relative to active-only methods, but the difference between comparable local and communicating control was small [2]. This motivates a strong combined P/Q baseline and cautions against promising a MARL advantage.

The 2019 oscillation paper shows that controller implementation in quasi-steady-state simulation can introduce numerical oscillations [3]. Convergence and timestep sensitivity therefore become validation requirements, not incidental simulator settings.

The 2019 load-model paper studies voltage-dependent residential loads on a 12-house network [4]. A load time series and a voltage-dependent load model are different inputs; the citation does not itself supply downloadable profiles. We need the actual profiles and their provenance, plus the intended constant-power or ZIP assumptions.

Evidence limitation: the two IEEE links could not be opened directly during planning. The claims above were checked against author-affiliated institutional abstracts, not a full-text review. Obtain the papers before reproducing their parameters or algorithms. The exact topology and size of the larger-network alternative [5] remain unverified.

## Phase 1 — Acquire the benchmark and agree the scope

Owner: Alex requests the model; implementation proceeds once it arrives. The email draft below is prepared for Alex to send; no email has been sent.

Request:

- Native model files, simulator/version, dependencies, usage permission, and the exact paper/model revision they reproduce.
- Household connections, phases and neutral representation, transformer/source settings, line impedances and units, conductor ampacities, and transformer ratings.
- PV locations, nameplate and inverter ratings, capability rules, nighttime VAR behavior, and existing controller definitions.
- Per-house load and PV/irradiance profiles, timestamps, interval length, units, time zone, missing-data handling, and whether the data are measured or generated.
- ZIP coefficients or appliance/load-model definitions, if used, and a known reference run with voltage, power, losses, and curtailment outputs.
- Recommended high-PV example, permitted parameter ranges, and the full texts or accepted manuscripts of the cited papers.

Use the professor's offered meeting to confirm: the primary metric; the accepted voltage band and current/thermal interpretation; whether OpenDSS conversion is required; whether MAPPO is expected; and the remaining submission deadline. Default to thermal loading rather than short-circuit protection, pending that clarification.

Deliverable: model/data inventory, source/license manifest, and recorded scope decisions.

Gate: a usable model with a reproducible reference operating point. If files are delayed, continue software repairs and interface work; do not invent benchmark parameters. Consider the larger-network option only after checking its availability and implementation cost with the professor.

## Phase 2 — Repair reusable infrastructure and validate the LV model

Before reuse, fix the thermal-rating initialization that resets the active OpenDSS circuit. Use an isolated solver context or precomputed, documented ratings. Add a cold-cache regression test that verifies voltage, losses, currents, PV count, and load multiplier remain consistent before and after thermal measurement.

Resolve checkpoint compatibility with explicit provenance. The old three-agent weights are historical artifacts; train new policies for the LV model. Preserve the original 33-bus results as a preliminary study and correct claims that bounded search proved physical infeasibility or that 0.005 pu exceedance meant voltage compliance.

Generalize the environment beyond hardcoded buses (6,18,33), three agents, 400 kW PV, and 500 kVA inverters. Read agent count, phases, ratings, observation fields, and limits from a versioned model configuration. Use one agent per controllable PV inverter; do not assume every house has PV until confirmed.

First reproduce the supplied model in its native simulator. Reuse OpenDSSDirect if an equivalent OpenDSS model is supplied or conversion can be checked against reference outputs. Preserve phase and neutral details. The existing balanced reference solver is not an independent validation of an unbalanced LV model.

Validate no-PV, unity-PF PV, positive/negative Q perturbations, and active-power curtailment. Check actual delivered P/Q, capability, phase voltages, power balance, losses, and thermal quantities. Use supplied ratings; where absent, label assumptions and run sensitivity analysis instead of deriving arbitrary ratings to create overloads.

Deliverable: LV model configuration and a reproducible validation report.

Gate: deterministic repeated solves, documented comparison tolerances, and agreement with supplied reference cases. No training before this gate.

## Phase 3 — Establish a fair control opportunity

Build a small development suite before large training runs: high solar/light demand; low solar/high demand; uneven household demand; unequal PV availability; and representative solar ramps. Use supplied profiles and defensible parameter ranges. Log every tested case, including cases that do not favor coordination.

Compare on identical inputs:

1. Unity power factor at available PV power.
2. Fixed Q settings, including positive and negative settings and a validation-selected fixed policy used unchanged across test conditions.
3. Local Volt–VAR.
4. Local Volt–Watt.
5. Combined local Volt–VAR/Volt–Watt with documented priority and capability handling.
6. A centralized constrained optimizer or bounded best-found search over P/Q.

Distinguish one fixed policy across scenarios from choosing a different best uniform action for each scenario. Tune baseline curves on training/validation data only. Give all controllers the same ratings, limits, operating assumptions, and applicable objective terms. Centralized control has more information and serves as an engineering reference, not an equally informed competitor.

Use one strict feasibility tolerance, provisionally 1e-6 pu beyond the voltage band, and document solver tolerances. Keep any larger screening margin separate. Re-solve selected actions and verify them independently where the model permits. A failed search means no solution was found, not proven infeasibility.

Advance to substantive MARL training if reference control reproducibly improves voltage compliance, or reduces curtailed energy at comparable voltage/thermal compliance. Require repeatable improvement across several development cases or whole days that exceeds solver and timestep variability. Freeze the practical improvement threshold after baseline characterization and before learning/final evaluation; a provisional target is a 5% relative reduction in curtailed energy when baseline curtailment is non-negligible, accompanied by absolute kWh differences.

If the reference cannot improve over well-tuned local control, keep a bounded learning comparison for the course objective and emphasize baseline/load-model sensitivity. Discuss the larger network before another network change. Do not expand until a favorable result appears.

Deliverable: case-level baseline/reference results and a written train/limit/switch decision.

## Phase 4 — Add profiles and a validated control loop

Start with static cases, then run quasi-steady-state time series over complete days using the supplied resolution. Separate exogenous profile advancement, controller updates, and any inner equilibrium iterations.

At a timestep, apply simultaneous inverter actions, solve, measure, and update according to the declared timing model. For equilibrium droop comparisons, implement documented convergence tolerances, maximum iterations, and damping or a verified sensitivity-based method informed by [3]. Record nonconvergence separately from electrical violations. Check a smaller timestep/control interval and representative controller-gain changes. Do not mistake numerical oscillation for physical instability or reward a policy merely because a baseline was implemented poorly.

Preserve per-phase extremes rather than averaging away violations. Integrate curtailed energy and losses using actual timestep durations. Compare constant-power and supplied ZIP load assumptions as a sensitivity study. Keep measured, generated, and perturbed profiles explicitly identified.

Split complete days or profile families into training, validation, and untouched test sets before tuning. Avoid adjacent-timestep leakage. Use all controllers on the same held-out days.

Deliverable: repeatable daily evaluation and convergence diagnostics.

## Phase 5 — Train a tested CTDE controller

Use a shared local actor with a centralized training critic. Local observations include normalized voltage deviation, own available PV, own P/Q, local load when observable, and previous actions. Include local phase/agent descriptors only when justified. The critic may use feeder-wide measurements during training.

Use a tested MAPPO implementation once the environment gate passes. Verify action/log-probability consistency, advantage calculation, episode termination, checkpoint reload, and local-only execution. Add only temporal features supported by the environment: profiles alone do not prove long-horizon control benefits; previous actions, ramps, or actuator timing provide explicit coupling when modeled.

The shared objective penalizes voltage violations and curtailment, plus thermal overload where defensible ratings exist. Log all terms. Add losses, reactive effort, or fairness only with a declared rationale and apply the same evaluation priorities to baselines. Capability projection enforces inverter limits; a soft reward does not guarantee feeder safety.

Run a small overfit/debug test, then at least three seeds within the measured runtime budget. Choose checkpoints on validation only. Track action saturation, entropy, critic error, reward terms, convergence, and validation performance. Compare centralized-critic training with independent local training under comparable budgets if claiming a coordination benefit.

Deliverable: versioned checkpoints, normalization/configuration, training logs, and validation results.

## Phase 6 — Freeze evaluation and rebuild deliverables

Freeze model, profiles, limits, baseline tuning, objective, checkpoints, and software versions before evaluating the final test set. Report attempted timesteps/days, failures, voltage violation duration and worst exceedance, curtailed kWh and fraction of available PV energy, losses, thermal loading, per-house curtailment, control variation, and inference cost. Show paired day-level comparisons and variability across seeds; do not count adjacent timesteps as independent evidence.

Present both successful and unsuccessful scenarios. Explain whether useful actions differ by house or time and whether learning closes any gap to the centralized reference. Distinguish demonstrated voltage/energy improvements from numerical convergence behavior.

Rebuild the notebook, static HTML, and poster from one versioned result bundle and identified checkpoints. Add a feeder diagram, representative voltage/P/Q traces, energy comparisons, convergence evidence, and limitations. Package data or retrieval instructions and permitted model artifacts so another machine can reproduce the demonstration.

Success can mean a learned controller improves the selected primary metric, matches a strong local controller with an explained limitation, or establishes that this benchmark leaves little learning headroom. The outcome must be supported by a reliable experiment.

## Proposed work allocation and first milestone

Planning estimate after model receipt: 3 hours acquisition/scope; 7 hours infrastructure and model validation; 7 hours baselines/reference; 7 hours profiles/convergence; 10 hours training/evaluation; 6 hours presentation and reproducibility. Total target: 40 working hours, excluding waiting for files and unattended compute. Confirm the available budget with the professor; substantial model conversion may require reducing scope.

If time is tight, prioritize a verified 12-house benchmark, strong baselines, a bounded three-seed learning comparison, and clear reporting. Defer the larger network, economics/tariffs, and dynamic protection studies.

The next milestone is a validated 12-house reference case plus a small baseline/reference comparison showing whether better P/Q choices can reduce violations or curtailed energy. This replaces further training on the current three-inverter setup as the immediate priority.

## Draft model-request email — not sent

To: Rachana Subedi (address to be confirmed)
CC: Professor (address to be confirmed)
Subject: Request for 12-house LV feeder model for PV inverter control project

Hi Rachana,

My professor suggested contacting you for the 12-house LV benchmark used in the group's PV inverter voltage-control studies. I am pivoting my project from a three-inverter 33-bus experiment to residential LV control, comparing learned P/Q policies with Volt–VAR, Volt–Watt, and centralized reference control.

Could you share the model files and any associated household load/PV profiles, controller settings, and a reference run? It would also help to know the simulator/version, phase connections, line and transformer ratings, load-model assumptions, and any restrictions on using or sharing the files for a class project. If possible, please point me to the exact benchmark revision and papers the files reproduce.

Thank you,
Alex

## References and access status

[1] Tonkoski, Lopes, and El-Fouly, Coordinated Active Power Curtailment of Grid Connected PV Inverters for Overvoltage Prevention (2011). DOI: https://doi.org/10.1109/TSTE.2010.2098483. Institutional abstract checked: https://portal.fis.tum.de/de/publications/coordinated-active-power-curtailment-of-grid-connected-pv-inverte/

[2] Mahat et al., Techno-economic Analysis of PV Inverter Controllers for Preventing Overvoltage in LV Grids (2020). DOI: https://doi.org/10.1109/SPEEDAM48782.2020.9161888. Institutional abstract checked: https://portal.fis.tum.de/en/publications/techno-economic-analysis-of-pv-inverter-controllers-for-preventin/

[3] Duwadi et al., Numerical Oscillation Prevention for PV Inverter Controllers in Quasi-Steady-State Simulators (2019). DOI: https://doi.org/10.1109/PESGM40551.2019.8973451. Author-institution abstract checked: https://www.pnnl.gov/publications/numerical-oscillation-prevention-pv-inverter-controllers-quasi-steady-state-simulators

[4] Dos Reis et al., Impact of Residential Load Models for Overvoltage Prevention Studies in PV-Rich LV Grids (2019). DOI: https://doi.org/10.1109/PTC.2019.8810636. Institutional abstract checked: https://digitalcommons.mtu.edu/michigantech-p/15169/

[5] Professor-suggested larger-network alternative: https://ieeexplore.ieee.org/abstract/document/6194986. Full bibliographic details and model availability remain to be verified.
