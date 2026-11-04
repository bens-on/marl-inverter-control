# Coordination-gap audit

The milestone was a small set of independently verified operating points where every uniform P/Q setting and local Volt–VAR leave the 0.95–1.05 pu band, and a heterogeneous coordinated setting returns to the band. That collection was not found.

The original three-inverter benchmark (400 kW / 500 kVA at buses 6, 18, and 33) is unchanged. This audit uses a separate synthetic spatial-demand model in `src/grid_controller/adaptive_scenarios.py`. Five load regions split the two no-PV laterals from the three PV paths. Four-region cases still load. Conditions are constructed, not measured.

## Gate

A candidate is kept only if AC power flow shows all of the following:

- every uniform action with P in {1, 0.5} and Q in {−1, −0.5, 0, 0.5, 1} has worst exceedance above 0.005 pu
- local Volt–VAR also exceeds 0.005 pu
- voltage-first coordinate search finds a point at or below 1e-6 pu exceedance
- the independent backward/forward sweep matches that point
- the feasible action is heterogeneous (Q fractions differ by at least 0.25, or only some inverters curtail)

The collection is kept only if it also contains both reactive injection and absorption, action transfer between members fails, and one fixed joint action cannot clear every member.

## What was examined

`scripts/discover_coordination_gap.py` evaluated 120 candidates:

- designed opposing laterals on the original 400 kW / 500 kVA ratings
- sampled 800 kW / 1000 kVA high-PV cases
- one low-headroom pass at 950 kW / 1000 kVA

Outcomes in `results/coordination_gap/report.json`:

- 117 candidates: at least one uniform P/Q setting already inside the band
- 3 candidates: uniform settings and Volt–VAR fail, and search also fails
- 0 accepted coordination witnesses

The three search-infeasible points overload the no-PV laterals (buses 19–25) on the original ratings. The worst voltage is then away from the inverters. Full +Q is the best uniform choice and the search does not improve on it. Those cases are capability limits, not evidence that agents need different useful actions.

On the 800 kW / 1000 kVA and 950 kW / 1000 kVA variants, a simple common setting was enough in every sampled case. Earlier files in `configs/adaptive_witnesses.json` that looked like witnesses were rejected: local Volt–VAR already cleared them, and two searched solutions were themselves a single common Q.

## Conclusion

For this feeder, these inverter sites, and the synthetic conditions tried, local Volt–VAR or one constant P/Q command already does what centralized search can do. There is no verified set where coordination is necessary. Longer training or a MAPPO swap is not justified on this scope.

Reproduce with the project virtual environment:

```
PYTHONPATH=scripts python scripts/discover_coordination_gap.py
PYTHONPATH=scripts python scripts/verify_adaptive_cases.py
python -m unittest tests.test_adaptive_scenarios -q
```
