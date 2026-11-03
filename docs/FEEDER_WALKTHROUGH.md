# Verify the 33-bus feeder yourself

This milestone implements the original balanced Baran–Wu feeder in OpenDSS, before adding PV or learning. Your existing notebook is unchanged.

## 1 Activate your environment

From the project directory:

```sh
source .venv/bin/activate
```

The existing research dependencies provide NumPy and OpenDSSDirect.py. No new packages are required.

## 2 Inspect the source

Open `data/feeders/ieee33/source/case33bw.m`. The literal bus table contains kW and kvar; the literal branch table contains ohms. The MATLAB code at the bottom converts these units when executed. Our narrow parser reads the original tables without executing MATLAB. It rejects unsupported shapes, units, shunts, transformer fields, and radial topology. It is not a general MATPOWER converter.

The specified load totals are 3715 kW and 2300 kvar. There are 33 buses, 32 closed branches, and five disabled tie branches.

## 3 Generate the OpenDSS files

```sh
python scripts/convert_feeder.py
```

This regenerates `Master.dss`, `Lines.dss`, `Loads.dss`, and `provenance.json` under `data/feeders/ieee33/`. Any manual edits to these generated files will be overwritten. Keep future PV modifications in separate files.

Inspect the first line and load definitions and compare their numbers with the source tables. Bus labels remain 1 through 33. Three-phase load kW/kvar values are totals, not per-phase loads.

## 4 Run the electrical checks

```sh
python scripts/check_feeder.py
```

Expected base-case results (rounding may vary slightly):

- Minimum voltage: 0.913090 pu at bus 18.
- Maximum voltage: approximately 1.000000 pu.
- Real losses: 202.6771 kW.
- With loads reduced to 90%: minimum voltage 0.922443 pu and losses 161.6419 kW.
- Restoring loads reproduces the original voltage profile.

The script compares all bus voltages against a separate backward/forward sweep calculation using the original data, an ideal slack source, and balanced constant-PQ loads. It requires maximum voltage disagreement <= 1e-6 pu and loss disagreement <= 0.01 kW. This independently checks the solver translation, but both calculations share source data; it is not an independent audit of the published data or a MATLAB execution.

The script writes per-phase voltages and reference voltages to `results/feeder_check/voltages.csv`, and engine versions and numeric summaries to `summary.json` in the same directory. These generated outputs are ignored by Git.

The base case is below the project's 0.95 pu study band. That is a legitimate result, not an instruction to alter the model to force passing voltages.

## 5 Run tests

```sh
python -m unittest discover -s tests -v
```

The feeder tests check source totals, no-load behavior, known base-case values, rejection of ambiguous units, and actual OpenDSS agreement with the independent reference.

## Modeling assumptions to understand

- Balanced three-phase, 12.66 kV line-to-line, 60 Hz. This reproduces a balanced power-flow reference, not a detailed physical three-phase feeder.
- The source has a tiny nonzero impedance to approximate the ideal reference slack. Its effect is checked numerically.
- Line length is set to one bookkeeping unit; R/X preserve total branch impedance. Those lengths are not real distances.
- Zero-sequence impedances equal positive-sequence impedances as placeholders. Do not use this model for fault or unbalance claims.
- Loads remain constant PQ between 0.5 and 1.5 pu, explicitly avoiding OpenDSS's default low-voltage model transition for this base case.
- Five tie lines are disabled rather than closed. There are no PV inverters yet.
- Thermal ratings are unknown. Do not compute overload conclusions from OpenDSS defaults.

Next: add one inverter in a separate DSS file, hold active power fixed, and compare negative, zero, and positive reactive-power injections.
