"""Command-line tools"""

from __future__ import annotations

import argparse
from dataclasses import replace
import sys
from pathlib import Path

from configs.data_config import DEFAULT_DATA_PATH, LEGACY_INPUT_COLUMNS as INPUT_COLUMNS
from thermal_twin.data import DatasetValidationError, inspect_dataset


def main(argv: list[str] | None = None) -> int:
    """Run the CLI, returning a nonzero status for invalid datasets."""
    parser = argparse.ArgumentParser(prog="thermal-twin", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect", help="Validate the original air-cooling CSV")
    inspect.add_argument(
        "--data", type=Path, default=DEFAULT_DATA_PATH,
        help="CSV path (default: %(default)s, relative to the current directory)",
    )
    audit = commands.add_parser("audit", help="Legacy F: create descriptive tables and publication figures")
    audit.add_argument("--data", type=Path, default=DEFAULT_DATA_PATH, help="Air-cooling CSV path")
    audit.add_argument("--cases", type=Path, help="CASES.csv path (default: beside the dataset)")
    audit.add_argument("--dictionary", type=Path,
                       help="DATA_DICTIONARY.csv path (default: beside the dataset)")
    audit.add_argument("--output", type=Path, default=Path("results/audit"),
                       help="Output directory (default: %(default)s)")
    preprocess = commands.add_parser("preprocess", help="Extract approximately steady operating observations")
    preprocess.add_argument("--data", type=Path, default=DEFAULT_DATA_PATH, help="Air-cooling CSV path")
    preprocess.add_argument("--output", type=Path, default=Path("data/processed/steady_state.csv"))
    preprocess.add_argument("--diagnostics", type=Path, default=Path("results/preprocessing"))
    preprocess.add_argument("--min-dwell-minutes", type=float,
                            help="Minimum retained duration after settling (default: preprocessing config)")
    preprocess.add_argument("--initial-settling-minutes", type=float,
                            help="Initial interval to discard (default: preprocessing config)")
    preprocess.add_argument("--stability-window-minutes", type=float,
                            help="Sliding stability window (default: preprocessing config)")
    commands.add_parser("setpoint", help="Build canonical P, inlet, S tables and analyses")
    args = parser.parse_args(argv)
    try:
        if args.command == "setpoint":
            from thermal_twin.setpoint import main as release
            release()
            print("Canonical release in data/derived/setpoint and results/setpoint")
            return 0
        if args.command == "preprocess":
            from configs.preprocessing_config import DEFAULT_PREPROCESSING_CONFIG
            from thermal_twin.preprocessing import run_preprocess
            overrides = {name: value for name, value in {
                "minimum_dwell_minutes": args.min_dwell_minutes,
                "initial_settling_minutes": args.initial_settling_minutes,
                "stability_window_minutes": args.stability_window_minutes,
            }.items() if value is not None}
            try:
                config = replace(DEFAULT_PREPROCESSING_CONFIG, **overrides)
            except ValueError as exc:
                parser.error(str(exc))
            result = run_preprocess(args.data, output=args.output, diagnostics=args.diagnostics, config=config)
            print(f"Saved {len(result.observations)} steady operating observations: {args.output}")
            print(result.case_counts[["case_id", "accepted_operating_periods"]].to_string(index=False))
            print(f"Diagnostics: {args.diagnostics / 'report.md'}")
            print("Counts are nonoverlapping operating periods; statistical independence is not established.")
            return 0
        if args.command == "audit":
            from thermal_twin.audit import FAN_UNIT_NOTE, run_audit
            quality = run_audit(args.data, cases_path=args.cases,
                                dictionary_path=args.dictionary, output=args.output)
            print(f"Audit complete: {args.output / 'report.md'}")
            print(f"{quality['rows']} rows; {quality['transition_rows']} transition rows; "
                  f"{quality['incomplete_cpu_temperature_rows']} incomplete CPU-temperature rows")
            print(FAN_UNIT_NOTE)
            return 0
        report = inspect_dataset(args.data)
    except DatasetValidationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: Could not read inputs or write outputs: {exc}", file=sys.stderr)
        return 1

    print(f"Validated HEATWISE air-cooling dataset: {args.data}")
    print(f"Original CSV: {report.rows} rows x {report.columns} columns")
    print("Experimental cases: " + ", ".join(
        f"{case} ({count} rows)" for case, count in report.case_counts.items()
    ))
    print(f"Unlabeled transition rows: {report.transition_rows}")
    print("Historical selection columns: " + ", ".join(INPUT_COLUMNS))
    print(f"Individual CPU temperature columns: {len(report.cpu_temperature_columns)}")
    print(f"Time range (source local time): {report.start_time} to {report.end_time}")
    print("Time ordering: strictly increasing; timestamp spacing: 5 minutes")
    return 0
