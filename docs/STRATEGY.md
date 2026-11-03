# Establish achievable control before increasing training effort

Run `python scripts/centralized_reference.py` in the project virtual environment. This freezes the current actor and compares it with unity PF, Volt–VAR, and two centralized searches. It does not change ratings, placement, model weights, or the reward.

The bounded coordinate search starts from all baseline policies, full-Q candidates with several active-power levels, and four seeded random candidates. It tries six decreasing step sizes in every agent's P and Q coordinates. One search maximizes the existing reward; the other prioritizes minimum worst voltage violation, then mean squared violation, then curtailment. Each trial uses an AC solve. All baseline candidates are included, and reward search is checked not to regress from them.

Selected solutions are re-solved and independently checked against the balanced backward/forward sweep. JSON output contains delivered P/Q, voltage profiles, losses, search counts, failed solves, apparent power, and unused reactive capability. `results/centralized_reference/comparison.png` compares voltage severity and curtailment. This is best-found numerical search, not a global optimum or an infeasibility certificate.

## What this means for the research

The existing nine-case held-out grid has now been inspected repeatedly. Treat it as a diagnostic/validation grid. Reserve new profile families and operating points for the eventual final evaluation; do not tune on that final set.

Do not spend the remaining budget on longer training until a reference demonstrates meaningful room for improvement. If centralized search remains close to Volt–VAR, report that result honestly and investigate placements/capacities as separate documented experiments. Changing capacities also changes the study; do not silently replace the current benchmark.

Before claiming a capacity limitation, inspect the saved reactive headroom, broaden the search, and consider an independent optimizer. Before claiming learning superiority, use multiple training seeds, a validation-only checkpoint selection process, and a new final evaluation set.

Thermal constraints are still omitted because ampacities are unknown. Clarify the feedback's current/fault requirement before adding any current penalty. The controller remains a balanced static operating-point prototype, not dynamic protection.
