"""Prepare and validate one agency export without modifying its source."""
import argparse
import csv
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from export_data import FIELDS, load_export


def run(source, target):
    clean, issues = load_export(source)
    if target.exists():
        raise ValueError("choose a new output directory")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as temp:
        stage = Path(temp) / "handoff"
        stage.mkdir()
        with (stage / "clean.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(FIELDS)
            writer.writerows(record.as_csv() for record in clean)
        with (stage / "exceptions.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["source_record", "reason"])
            writer.writerows(issues)
        summary = {"source": source.name, "input_records": len(clean) + len(issues),
                   "accepted": len(clean), "quarantined": len(issues),
                   "ready_for_reporting": bool(clean) and not issues}
        (stage / "qa.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        stage.rename(target)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    try:
        summary = run(args.source, args.output_dir)
    except (ValueError, OSError, csv.Error) as error:
        parser.exit(1, f"Input or output error: {error}\n")
    print(json.dumps(summary, indent=2))
    return 0 if summary["ready_for_reporting"] else 2


if __name__ == "__main__":
    sys.exit(main())
