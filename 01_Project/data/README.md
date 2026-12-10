# Simulation data and access conditions

## Feeder

`feeders/lv12/source/12housenew.dss` is the supplied twelve-house OpenDSS model,
preserved byte-for-byte. `feeders/lv12/provenance.json` records its checksum,
supplier, citation, and the titles of associated reference documents. The papers
and IEEE standard are not redistributed in this project.

Network reference: R. Tonkoski, L. A. C. Lopes, and T. H. M. El-Fouly,
“Coordinated Active Power Curtailment of Grid Connected PV Inverters for
Overvoltage Prevention,” IEEE Transactions on Sustainable Energy, vol. 2,
no. 2, pp. 139–147, 2011, https://doi.org/10.1109/TSTE.2010.2098483.

The model was supplied by Rachana for course use with attribution. Public
redistribution permission was not established; this package is for the course
submission and demonstration, not an assertion of an open-data license.
The adapter explicitly monitors 240 V line-to-line household voltages. The source
file itself is unchanged. Inverters are 8.4 kVA with ±3.7 kvar limits subject to
capability; the transformer is 75 kVA. Branch ampacities are unavailable.

## Synthetic profiles

`../configs/lv12_learning_profiles_v1.json` contains 24 complete days, 48 half-hour
samples per day, and 12 households per sample. The manifest assigns whole days to
12 training, 4 validation, and 8 reserved-final episodes. Every split contains
sunny, cloudy, high-demand, and uneven-household families. The final split has
already been evaluated; it is not available for future tuning.

`../scripts/make_lv12_learning_profiles.py` defines the analytic generator, seed
20261123, and distributions. No measured observations or supplied-paper input arrays
were available. Calendar dates identify synthetic episodes. No downloaded dataset
or runtime credentials are needed.

- `timestamp`: ISO 8601 with UTC offset; declared timezone America/Chicago.
- `duration_seconds`: duration for which the sample is held constant, seconds.
- `load_kw`: 12 nonnegative household active demands, kW, ordered l1 through l12.
- `irradiance_kw_m2`: 12 irradiances, kW/m², ordered pv_h1 through pv_h12.
- `splits`: disjoint whole-day IDs; complete local-day coverage is checked.

Available AC power is measured by an isolated nominal-voltage PV probe. Delivered
active power, reactive power, voltage, transformer loading, and network losses are
read after the AC solve. Energy integrates power over explicit sample durations.
Failures invalidate full-period energy rather than counting as zero curtailment.
No test-derived feature normalization is used.

## Results and traceability

`../results/lv12_learning_v1/final_evaluation.json` contains saved interval results;
`freeze.json` and `baseline_selection.json` document selection before final use.
`../report/lv12_learning/study_summary.json` includes final and per-day metrics,
validation histories, source/checkpoint hashes, and study environment versions.
`numerical_crosscheck.json` links the separate current-injection checks to the
raw final-results checksum. It tests fixed delivered P/Q using shared network data,
not physical-model correctness or transient dynamics.
