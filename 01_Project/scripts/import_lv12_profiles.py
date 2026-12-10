"""Import explicit per-house CSV columns; no guessed units or irradiance conversion.

Columns: timestamp, duration_seconds, split, load_h1_kw ... load_h12_kw,
irradiance_h1_kw_m2 ... irradiance_h12_kw_m2.
"""

import argparse, csv, json, hashlib, sys, tempfile
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from grid_controller.lv12_profiles import read_profiles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timezone", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument(
        "--kind", choices=["measured", "paper_supplied", "synthetic"], required=True
    )
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Refusing to overwrite a versioned manifest")
    zone = ZoneInfo(args.timezone)
    days = {}
    splits = {}
    day_splits = {}
    with args.csv.open(newline="") as handle:
        reader = csv.DictReader(handle)
        required = (
            {"timestamp", "duration_seconds", "split"}
            | {f"load_h{i}_kw" for i in range(1, 13)}
            | {f"irradiance_h{i}_kw_m2" for i in range(1, 13)}
        )
        if not required.issubset(reader.fieldnames or []):
            parser.error(
                "Missing columns: "
                + ", ".join(sorted(required - set(reader.fieldnames or [])))
            )
        for row in reader:
            stamp = datetime.fromisoformat(row["timestamp"])
            if stamp.tzinfo is None:
                parser.error("Timestamps must include UTC offsets")
            date = stamp.astimezone(zone).date().isoformat()
            day_id = "day_" + date
            split = row["split"]
            if split not in ("development", "training", "validation", "reserved_final"):
                parser.error("Unknown split")
            if day_id in day_splits and day_splits[day_id] != split:
                parser.error("A complete day must stay in one split")
            day_splits[day_id] = split
            if day_id not in days:
                days[day_id] = dict(id=day_id, date=date, samples=[])
                splits.setdefault(split, []).append(day_id)
            days[day_id]["samples"].append(
                dict(
                    timestamp=stamp.isoformat(),
                    duration_seconds=float(row["duration_seconds"]),
                    load_kw=[float(row[f"load_h{i}_kw"]) for i in range(1, 13)],
                    irradiance_kw_m2=[
                        float(row[f"irradiance_h{i}_kw_m2"]) for i in range(1, 13)
                    ],
                )
            )
    if not days:
        parser.error("Empty input")
    payload = dict(
        schema=1,
        timezone=args.timezone,
        provenance=dict(
            kind=args.kind,
            source=args.source,
            input_csv_sha256=hashlib.sha256(args.csv.read_bytes()).hexdigest(),
        ),
        pv_ids=[f"pv_h{i}" for i in range(1, 13)],
        load_ids=[f"l{i}" for i in range(1, 13)],
        splits=splits,
        days=list(days.values()),
    )
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "validate.json"
        path.write_text(json.dumps(payload, allow_nan=False))
        read_profiles(path)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")
    print("Validated and wrote", args.output)


if __name__ == "__main__":
    main()
