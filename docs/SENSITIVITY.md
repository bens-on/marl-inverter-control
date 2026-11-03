# Controlled inverter sensitivity study

Run `python scripts/sensitivity_study.py` with the project virtual environment active. Results and figure are saved under results/sensitivity. No base feeder or trained checkpoint is changed.

Six configurations compare the original three sites at buses 6/18/33 (1500 kVA total), the same sites with 1800 or 2250 kVA, two alternate three-site placements at 1500 kVA, and six sites sharing 1500 kVA. Total available PV is held at 1200 kW times the solar fraction in all configurations. Each site's rating and PV power are allocated equally. Increasing agent count also redistributes generation geographically, so its effect is a distribution-of-resources effect, not a pure learning-algorithm effect.

Every configuration uses the same nine previously inspected diagnostic scenarios and the same voltage-first search procedure, with conventional/full-Q/random starting candidates. The higher-dimensional six-agent search requires more function evaluations; numerical search is not equally difficult across dimensions. Results are best found, not proven optimal or infeasible. The current learned actor is not transferred to changed configurations.

Voltage-first search minimizes worst band exceedance, then mean squared exceedance, then curtailment. It can sacrifice solar power for voltage improvement. Interpret the curtailment panel alongside voltage results. Every selected result is checked against an independent balanced power flow, and every trial checks actual delivered powers and capability. Search-trial failures are reported in JSON; an initial or final solve failure aborts the study.

The two alternative placements are exploratory candidates, not an exhaustive siting optimization. The diagnostic grid is not representative of an entire year. Thermal constraints and equipment cost remain outside this experiment. A final design needs branch ratings, broader scenarios and a new untouched test set.
