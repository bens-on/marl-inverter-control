# Check one inverter manually

Run this after completing the no-PV feeder checks. The standalone `data/feeders/ieee33/SinglePV.dss` adds a PVSystem at bus 18, the lowest-voltage bus in the original case. This location is an experiment choice, not optimized placement. Master.dss remains the no-PV reference and the converter does not overwrite SinglePV.dss.

## Run the experiment

From the project root:

```sh
source .venv/bin/activate
python scripts/check_single_inverter.py
```

The script reloads the feeder for each case, adds the inverter, and changes only its Q command. It holds active power at 400 kW with a 500 kVA nameplate. Available reactive headroom is 300 kvar; the experiment uses -200, 0, and +200 kvar, all within capability.

OpenDSS terminal powers are positive into an element. The script negates their sum to report positive injection into the feeder. It checks actual delivered P and Q within 0.001 kW/kvar of their requests, rather than assuming commands were obeyed.

## Inspect your results

- Negative Q absorbs reactive power: bus 18 is approximately 0.930871 pu, with 179.640 kW feeder losses.
- Zero Q gives approximately 0.943639 pu at bus 18, with 159.630 kW losses.
- Positive Q injects reactive power: bus 18 is approximately 0.955836 pu, with 146.871 kW losses.
- Actual active injection remains 400 kW in all cases.

Compare these cases to each other to isolate the effect of Q. Comparing to the original no-PV case also includes the effect of adding 400 kW of generation.

The minimum feeder voltage is at bus 33 in all three cases: approximately 0.920827, 0.922999, and 0.925026 pu respectively. Even when bus 18 is within the study band, another part of the feeder remains undervoltage. This experiment does not establish that one inverter can regulate the whole network.

All 33 bus voltages and losses are compared to the independent balanced sweep, representing the inverter as negative P/Q load at bus 18. Tolerances are 1e-6 pu and 0.01 kW. Per-phase voltages are saved in `results/single_inverter/voltages.csv`; delivered powers, local and minimum voltages, losses, and engine version are in `results/single_inverter/summary.json`.

## Inspect the DSS settings

The PV model uses fixed irradiance, unity efficiency, constant P/Q operation over 0.5–1.5 pu, and active-power priority. These settings isolate the effect of Q in a static experiment; they are not a calibrated solar plant or a nighttime capability model. There is no automatic Volt–VAR controller enabled.

Reference for these properties: https://dss-extensions.org/dss-format/PVSystem.html

## Repeat validation

```sh
python scripts/check_feeder.py
python -m unittest discover -s tests -v
```

The tests also confirm that loading Master.dss alone still produces a no-PV case. Results are generated locally and ignored by Git.
