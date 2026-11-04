# Policy behavior inspection

Run `python scripts/inspect_policy.py` to reload the three validation-selected policies, compare them with full available P plus maximum positive Q, and generate response plots under results/policy_behavior. The reserved final set is not evaluated.

Response panels vary local voltage from 0.88 to 1.08 pu at 5%, 50%, and 100% solar for each agent identity. Lines average three seeds and shading spans their range. P is expressed as a fraction of available solar; Q as a fraction of capability remaining after choosing P. These are network-input probes, not AC-feasible scenario claims. In particular, the upper voltage probes extend beyond the predominantly undervoltage training experience.

The actors request 97.56–99.92% of positive reactive headroom across these probes, including high-voltage probes. The policies vary little with inputs and do not show a useful reversal to absorption. This is evidence that they mostly learned a saturated positive-Q response, not evidence of sophisticated coordination.

The maximum-Q baseline uses project_action via the actual simulator environment, keeping full available active power. Across 36 core cases it has mean worst exceedance 0.001550 pu, versus 0.001564–0.001661 for learned seeds. Both violate the band in 9 cases. The baseline curtails essentially no solar, versus 0.191–0.452% mean curtailment for learned policies, and has better mean reward than every learned seed. On 24 stress cases the baseline matches Volt–VAR (both request full Q), while learned seeds remain slightly worse. No solver failures occurred across 240 evaluations (60 conditions times four policies).

Do not claim the agents have learned general voltage regulation. The experiment so far supports the conclusion that a nearly constant action suffices to match learned performance in this undervoltage-dominated operating range. Before changing training, investigate physically justified generation/load/source-voltage conditions that require different actions, preserving all original benchmarks. Do not manufacture high-voltage observations and present them as real feeder outcomes. No policy weights were modified in this inspection.
