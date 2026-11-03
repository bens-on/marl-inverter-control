# Three-agent CTDE starting experiment

Three 500 kVA inverters at buses 6, 18, and 33 have up to 400 kW available each. These remain provisional placements and ratings. MultiPV.dss is separate from the base and single-inverter models.

Run from the root with the virtual environment activated:

```sh
python scripts/train_marl.py --updates 100 --seed 469
python -m unittest discover -s tests -v
jupyter lab notebooks/02_three_agents.ipynb
```

The trainer runs 1600 one-step scenarios by default. Each scenario resets load and sunlight, observes full-P/zero-Q voltages, samples three simultaneous actions, and scores the resulting AC solve. Each actor sees only its own voltage, solar availability, and one-hot identity. All actors share weights. A centralized critic sees all 33 voltages plus load and solar and estimates the team reward for variance reduction. Training uses the sum of latent Gaussian log probabilities with a deterministic sigmoid/tanh action transform; it is vanilla policy gradient with a centralized baseline, not PPO or MAPPO. Independent snapshots make this a cooperative contextual decision problem, not long-horizon RL.

P/Q capability projection and measured terminal powers are checked for every action. Reward penalizes voltage-band exceedance and curtailment. Thermal penalties are intentionally excluded until ampacities are documented. There are no guarantees of voltage feasibility.

Training uses load 0.65–1.2 and solar 0.15–0.85. Nine held-out combinations use loads 0.5, 1.35, 1.5 and solar 0.05, 0.95, 1.0. All policies use identical cases and inverter limits. The final grid is evaluation-only, not a tuning set. Repeated tuning against it would require a new final test set.

The checkpoint at models/three_agents.pt contains actor and critic weights and metadata; results/marl/evaluation.json contains training rewards and per-case evaluation. Both directories ignore generated files in Git. A checkpoint reload is exercised before evaluation. Training is a single seed and is not a robust performance study. Optimizer state is not saved, so checkpoints are for inference rather than exact training resume. Features use physical pu/fraction scales and identity directly; no fitted normalizer is used.

First run: average reward unity -2.9986, Volt–VAR -0.8692, learned -0.9119; each policy has voltage violations in 6/9 cases. Higher reward is better. Learned control has not beaten Volt–VAR on this test. Solver failure in training aborts the run; evaluation action-solve failures are flagged separately. Initial reset failures also abort, rather than being silently discarded.

The notebook loads the saved actor, provides load/solar/controller selectors and manual P/Q fractions shared across agents, and displays delivered power and bus-voltage plots. It requires a live Python kernel. A final static report, poster, temporal environment, multiple-seed evaluation, and algorithm refinement remain future work.

## Simple topology

```mermaid
flowchart LR
 S[Grid source] --> B2[Bus 2] --> B3[Bus 3] --> B6[Bus 6: agent 1]
 B2 --> B22[Buses 19–22]
 B3 --> B25[Buses 23–25]
 B6 --> B18[Buses 7–18: agent 2 at 18]
 B6 --> B33[Buses 26–33: agent 3 at 33]
```

Intermediate buses on the main path are omitted for readability. Agents interact electrically through this shared feeder; a centralized critic trains the shared actor but does not issue commands during inference.
