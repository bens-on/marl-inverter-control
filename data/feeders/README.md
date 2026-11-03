# Feeder models

`ieee33/` now contains a balanced OpenDSS conversion of the original Baran–Wu case, without PV. Its original MATPOWER source and license are retained in `ieee33/source/`; `provenance.json` records the source URL, retrieval date, content hash, and modeling assumptions.

Follow `../../docs/FEEDER_WALKTHROUGH.md` to regenerate and check it. This is the unmodified base network; PV placement and the project's modified case come later.

No ampacities are supplied by the reference case. OpenDSS default line ratings must not be treated as verified engineering limits. Zero-sequence impedance is assumed, so this model has not been validated for faults or unbalanced operation.
