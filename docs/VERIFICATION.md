# Verify the trained three-agent prototype

Run `python scripts/verify_marl.py` with the project virtual environment active. It uses the existing frozen checkpoint; it does not retrain or modify policies.

For each of nine held-out conditions and three controllers, the script checks delivered inverter capability, commanded vs delivered power (through Environment.step), all bus voltages and total losses against a separate balanced sweep, and repeatability after a fresh reset. The checkpoint's stored line-file hash and bus identities are checked. This is not a complete checkpoint schema audit: the original checkpoint does not hash every model file.

Look at results/verification in this order:

1. voltage_profile.png: compare the three policies at the same 150% load / 95% solar condition. The green area is the study band. Bus number follows the source numbering, not a single electrical path; dotted lines locate the agents.
2. inverter_actions.png: see the P and Q each controller actually delivers in that same condition. The dashed line is available active power. Positive Q is injection. A bar below available P indicates curtailment.
3. held_out_comparison.png: compare all nine conditions. Lower is better in every panel. The first panel counts any voltage violation; the second distinguishes its severity; the third shows curtailment cost. Cases are equally weighted snapshots, not a time-weighted energy metric.

checks.json contains every case and numeric result. Failed solves are recorded and plots are withheld if any fail; physics/assertion failures stop verification. The script must finish with PASS. Results are ignored by Git and can be regenerated.

This verifies implementation consistency, not that learned control is optimal or safe for physical deployment. It uses one training seed and the already declared held-out grid. No branch overload conclusion is possible without ampacities. The independent sweep shares the original network data but not the OpenDSS solver.
