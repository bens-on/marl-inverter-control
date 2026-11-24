# LV implementation: validation, daily replay, and control headroom

November 23, 2026. This document supersedes the next-work list in LV12_IMPLEMENTATION.md. The first source-model audit remains a historical result.

## What is completed, and what still requires the supplier

Implemented: tolerance and algorithm sweeps, an independent numerical fixed-P/Q reference, available-AC-power probing, strict timestamped whole-day inputs, daily replay and energy accounting, five fixed-Q snapshot baselines, constrained centralized and common-P/Q reference searches, validation-only local-curve tuning, timing checks, tests, and presentation figures.

Pending external inputs: Rachana's confirmation of the explicit line-to-line monitoring adaptation, a reference output from her simulator/version, and the actual per-house time-series arrays. Only the model and three PDFs are present in rachana/. A connected-mail search found no matching additional messages. A focused request is prepared in `Project Status/03_Pivot/Rachana_Validation_Request.md`; it has not been sent. Supplier agreement and reproduction of the published daily results are not claimed.

## Validation findings

`validate_lv12.py` evaluates 72 combinations of monitoring, load, controller, and solver settings. Forty-six converge and are cross-checked. An independent current-injection solve agrees within 9.24e-7 pu over these cases. The tightly solved line-to-line cases agree between the normal and Newton algorithms/tolerance configurations within 6.04e-8 pu.

The independent solver uses a passive Y matrix and source-current vector exported from OpenDSS, plus its own nonlinear current-injection iteration. It accounts for constant-PQ loads becoming voltage dependent outside their specified VMinpu/VMaxpu range. PV powers are fixed to the measured delivered P/Q for the comparison. This validates the numerical operating point; it is not a second simulator, an independently derived feeder, validation of the native controller algorithm, or a model of inverter dynamics.

Zero-load/full-solar unity and Volt–Watt failures persist under increased iteration budgets and tighter tolerances. A diagnostic-only increase of PV Vmaxpu from 1.10 to 1.20 produces a converged solution, showing sensitivity to voltage-model behavior. That change is not applied to the baseline/reference study. A mixed-Q nonuniform case stalls under the normal algorithm at 1e-9 but converges at 1e-8 or with Newton at 1e-9. Therefore stricter tolerances are not assumed automatically to cure all failures.

The default research configuration is electrical tolerance 1e-8, P/Q and voltage control-change tolerance 1e-5, 500 electrical iterations, and 300 control iterations. These are declared numerical settings, separate from source-monitoring versus line-to-line-monitoring variants. The source file itself remains unchanged.

The two-winding transformer has a supplied 75 kVA rating on both windings. Loading uses the magnitude of summed terminal P+jQ divided by the corresponding winding kVA; the maximum winding ratio is constrained. This is a steady apparent-power rating check, not a temperature/aging model. Conductor ampacities remain unverified, so no line thermal-compliance claim is made.

## Actual-data import contract

`import_lv12_profiles.py` accepts a CSV with these explicit columns:

- timestamp: ISO 8601 with UTC offset;
- duration_seconds: interval duration;
- split: development, training, validation, or reserved_final;
- load_h1_kw through load_h12_kw;
- irradiance_h1_kw_m2 through irradiance_h12_kw_m2.

The importer requires a time zone, provenance kind, and source description. It does not guess units, infer missing data, convert AC-output profiles into irradiance, or silently sort/gap-fill records. If Rachana supplies DC or AC power rather than irradiance, document and validate the conversion before import. Reactive demand follows the supplied model's unity-power-factor loads; nonzero reactive-load profiles require an explicit extension.

Example after receiving a correctly formatted CSV:

```sh
.venv/bin/python scripts/import_lv12_profiles.py path/to/profiles.csv \
  --output configs/lv12_supplied_profiles_v1.json \
  --timezone America/Chicago --kind paper_supplied \
  --source 'Supplier, dataset version, and original units'
```

Use the dataset's actual time zone, not the example by default. Each sample is held over its explicit [timestamp, timestamp+duration) interval. The validator requires finite nonnegative twelve-house arrays, no gaps/overlaps, a complete local day (including daylight-saving day length), unique dates, and disjoint whole-day split membership. State is reset between days and retained across intervals. Exogenous values are applied explicitly in snapshot/static-control solves with the simulation clock set to elapsed time. This is quasi-static profile replay; fast inverter dynamics and delay/ramp behavior are not represented.

## Energy accounting and failed intervals

A separate nominal-240-V unity-PF circuit measures available AC power for each inverter using matching Pmpp, kVA, cut-in/out and fixed-temperature settings. The current probe explicitly supports the supplied no-efficiency/no-temperature-curve model; it refuses unsupported curves rather than silently treating DC power as AC availability.

Delivered power comes from actual terminal measurements. Available minus nonnegative delivered P gives curtailed power, integrated using interval duration. Network losses are similarly integrated to kWh. PV output exceeding the availability probe by more than 0.001 kW invalidates energy accounting for that interval. Tiny roundoff is recorded rather than interpreted as generation above availability.

Failed intervals remain in attempted hours and failure-or-violation fractions. Full-day curtailed/delivered energy and losses are null if any interval is invalid. Observed energy and curtailed-energy bounds remain visible; missing generation is not silently counted as zero. Voltage violations and transformer overloads are recorded separately and as a union, so simultaneous violations do not double-count hours.

## Demonstration profiles and results

The actual paper profiles are unavailable. `configs/lv12_synthetic_profiles.json` contains three explicitly analytic, synthetic days. Only the development day is used for the main comparison; a distinct validation day chooses a local-curve shift; the reserved-final day is not evaluated. The curves represent software/development evidence, not weather measurements or a paper reproduction. Nominal available AC energy on the development day is 712.05 kWh.

With voltage and transformer constraints both evaluated:

- Unity PF has 6.5 voltage-violation hours.
- Supplied-curve combined control with corrected monitoring has 5.5 voltage-violation hours and curtails 26.27 kWh.
- Fixed full reactive absorption clears the voltage band but overloads the transformer for 4.5 hours, with 6.53 kWh curtailed. It is not a feasible full-day comparator.
- Combined local curves shifted by −0.01 pu, chosen from four shifts on validation only, have no voltage or transformer violations and curtail 45.29 kWh. This experimental tuning is not an IEEE-compliance claim or an exhaustive optimum over all local policies.
- The best-found centralized reference has no voltage or transformer violations within the declared numerical tolerance and curtails 9.46 kWh. Its network losses are 30.14 kWh versus 24.54 kWh for the tuned local controller, a tradeoff the curtailment objective does not optimize away.
- Fixed positive Q has invalid intervals; its full-day energy totals are deliberately withheld.

An earlier voltage-only reference curtailed 1.88 kWh. That number is superseded: enforcing the known transformer rating raises the value to 9.46 kWh. Presentation materials must use the constrained result.

Every one of the 48 centralized development intervals was checked by the separate numerical reference; maximum voltage mismatch is approximately 4.84e-11 pu. Subdividing each held 30-minute input into two identical 15-minute inputs changes household maximum voltage by less than 9e-7 pu and daily curtailment by less than 4.5e-5 kWh across checked conventional policies. This tests time accounting and repeated settlement for the same waveform, not sensitivity to independently sampled finer-resolution weather.

## Snapshot reference comparison and interpretation

Four declared synthetic development cases compare unity, Volt–VAR, Volt–Watt, combined, five fixed-Q fractions, a common normalized P/Q reference, and per-inverter P/Q reference. Reference search uses bounded multi-start SLSQP, includes baseline-derived starting actions, checks actual delivered power, and re-solves the selected action. All reference results are best found, not global optimality or infeasibility certificates.

Both reference classes found voltage/transformer-feasible solutions in all four cases. Per-inverter versus common-action curtailed power was approximately 13.54 vs 17.25 kW at light load/full sun, 3.01 vs 3.20 kW at moderate load/full sun, and 1.78 vs 2.92 kW for uneven households. Both need effectively zero curtailment in the low-solar case. These are useful indications of control headroom, with a larger relative benefit under household diversity.

The centralized reference knows feeder-wide measurements and solves an optimization online. It is not a learned controller and does not prove that a local actor can reproduce its actions. The present results justify a bounded next learning experiment once model/data questions are resolved; they do not establish MARL superiority.

## Reproduce and present

```sh
.venv/bin/python -m unittest discover -s tests -q
.venv/bin/python scripts/validate_lv12.py
.venv/bin/python scripts/compare_lv12_reference.py
.venv/bin/python scripts/tune_lv12_baseline.py
.venv/bin/python scripts/replay_lv12_profiles.py configs/lv12_synthetic_profiles.json --include-reference
.venv/bin/python scripts/check_lv12_timing.py
.venv/bin/python scripts/build_lv12_figures.py
```

The synthetic manifest is versioned; its generator refuses overwrite. The replay script requires an explicit extra flag for reserved-final evaluation. Detailed JSON outputs are in results/lv12. Presentation PNGs and a compact result/code/data hash bundle are in report/lv12. SciPy is now part of the research dependency set; the evidence bundle records runtime versions.

Presentation sequence: (1) why the 33-bus study prompted a pivot; (2) supplied 12-house model and monitoring correction; (3) validation and failure accounting; (4) conventional-control voltage/energy/transformer tradeoffs; (5) centralized improvement headroom; (6) what actual profiles and new learning must still establish.

Next implementation milestone: supplier/reference confirmation and real profile replay, followed by a budgeted multi-seed CTDE experiment using the validated constraints and whole-day splits. Do not claim completed external confirmation or measured-profile evaluation in the meantime.
