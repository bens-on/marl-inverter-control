# Reproducible multi-seed evaluation

Run `python scripts/run_experiment.py --updates 200` in the virtual environment. It trains seeds 469, 470, and 471, saves separate validation-selected policies, and evaluates each against identical conventional baselines. The original models/three_agents.pt and earlier notebook are unchanged. All runs still use three 500 kVA inverters at buses 6, 18, and 33.

## Scenario separation

configs/scenarios_v1.json is the fixed synthetic manifest. It contains 256 training points, 24 validation points, 36 core evaluation points, 24 stress evaluation points, and 48 reserved final points. Exact points and IDs are disjoint. Core training/validation/evaluation share the provisional 0.75–1.2 load range; they are not a held-out-region claim. Stress uses 1.35–1.5 load. Solar spans 0.05–1.0. All points are independent uniform synthetic snapshots, not measured or time-weighted profiles.

The final reserved set is generated but never evaluated by this script. Reserve it for a frozen design; do not tune against it. Core and stress results become development evidence once inspected. File hashes record which manifest was used. The generator refuses to overwrite an existing manifest; version a new manifest explicitly if the design changes.

## Training and selection

Each update samples a batch of 16 training scenarios. The initial actor and every twentieth update (plus the last update) are scored on validation mean reward. Each seed keeps its best validation checkpoint. All seeds finish selection before evaluation starts. Checkpoints are inference artifacts, not full optimizer-state resume files. No PPO or temporal rollout is claimed: this remains one-step policy gradient with a centralized critic and a shared local actor.

Validation and evaluation reset/solve failures receive -100 reward and are logged. Failed training solves stop training so the issue cannot disappear into averages. Invalid actual powers or nonfinite training losses also stop the run.

## Results

results/experiment_v1/evaluation.json contains every case and summaries per split, policy, and seed. Report attempted cases, failures, violation fraction, failure-or-violation fraction, worst voltage exceedance, curtailment, losses, and reward. Physical metric means are over successful solves; failures remain explicit in attempted-case fractions. The plot shows each learned seed separately as a dot over its mean bar; it is not a confidence interval.

## Policy compatibility

src/grid_controller/experiment.py loads only schema-matching policies. The contract checks agent identities, ratings, input features, action mapping, and hashes of Master.dss, Lines.dss, Loads.dss, MultiPV.dss, core.py, and marl.py. A mismatch requires a matching checkout or deliberate retraining. Legacy checkpoints and legacy demo scripts remain separate and do not gain these checks automatically.

Still pending: documented branch ampacities and the meaning of current/fault feedback, realistic scenario profiles, temporal modeling if justified, an improved final demo, and final report/poster. Do not imply that synthetic multi-seed tests establish real-grid applicability.
