"""Reproduce the frozen HEATWISE selection and build case-separated tables."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import Delaunay

from configs.data_config import DEFAULT_DATA_PATH, EXPECTED_CASE_IDS, LEGACY_INPUT_COLUMNS as INPUT_COLUMNS
from thermal_twin.data import DatasetValidationError, load_dataset, validate_dataset
from thermal_twin.preprocessing import CPU_COLUMNS, TARGET_COLUMN, extract_steady_states

POWER, INLET, FAN = INPUT_COLUMNS
SERVER = "total_server_power_W"
FLOW = "tunnel_airflow_m3_h"
AUX = "auxiliary_electrical_power_W"
CPU_POWERS = tuple(c.replace("cpu_temp_C", "cpu_power_W") for c in CPU_COLUMNS)
RAW_UNITS = {
    POWER: "W", INLET: "degC", FAN: "unverified", SERVER: "W", FLOW: "m3/h",
    **dict.fromkeys(CPU_COLUMNS, "degC"), **dict.fromkeys(CPU_POWERS, "W"),
}
SPLIT = Path("configs/experiments/validation.json")
DERIVED = Path("data/derived")


def check_units(dictionary):
    air = dictionary.loc[dictionary["file"].eq(DEFAULT_DATA_PATH.name)]
    units = air.set_index("column")["unit"]
    if not units.index.is_unique:
        raise DatasetValidationError("Duplicate air channel definitions")
    for column, unit in RAW_UNITS.items():
        if units.get(column) != unit:
            raise DatasetValidationError(f"Expected {column} in {unit}")


def enrich(raw, observations):
    """Independently check interval membership, input means and sensor means."""
    missing = set(RAW_UNITS).difference(raw)
    if missing:
        raise DatasetValidationError(f"Missing channels: {sorted(missing)}")
    times = pd.to_datetime(raw["time_local"])
    extras = []
    for row in observations.to_dict("records"):
        window = raw.loc[times.between(row["start_time"], row["end_time"])]
        expected = pd.date_range(row["start_time"], row["end_time"], freq="5min")
        if (len(window) != row["sample_count"] or not window["case_id"].eq(row["case_id"]).all()
                or not expected.equals(pd.DatetimeIndex(times.loc[window.index]))):
            raise DatasetValidationError(f"Invalid membership for {row['observation_id']}")
        values = window[list(RAW_UNITS)].astype(float)
        if not np.isfinite(values.to_numpy()).all():
            raise DatasetValidationError(f"Incomplete channels for {row['observation_id']}")
        if not np.allclose(values[list(CPU_POWERS)].sum(axis=1), values[POWER], rtol=0, atol=1e-8):
            raise DatasetValidationError("Reported CPU total differs from individual powers")
        means = values.mean()
        checked = [*INPUT_COLUMNS, *CPU_COLUMNS]
        if not np.allclose(means[checked], [row[c] for c in checked], rtol=0, atol=1e-8):
            raise DatasetValidationError("Window means disagree with selected measurements")
        if not np.isclose(means[list(CPU_COLUMNS)].max(), row[TARGET_COLUMN], rtol=0, atol=1e-8):
            raise DatasetValidationError("Expected maximum of the 18 interval means")
        extra = means[[FLOW, SERVER, *CPU_POWERS]].to_dict()
        extra[AUX] = (values[SERVER] - values[POWER]).mean()
        extra["tunnel_airflow_m3_s"] = means[FLOW] / 3600
        extras.append(extra)
    return observations.join(pd.DataFrame(extras, index=observations.index))


def check_split(split):
    if set(split) != {"development", "held_out"} or not all(split.values()):
        raise DatasetValidationError("Both partitions must be specified")
    cases = split["development"] + split["held_out"]
    if len(cases) != len(EXPECTED_CASE_IDS) or set(cases) != EXPECTED_CASE_IDS:
        raise DatasetValidationError("Assign each experimental case exactly once")


def partition(table, split):
    """Assign whole cases before estimating anything from the measurements."""
    check_split(split)
    if set(table.case_id) != EXPECTED_CASE_IDS:
        raise DatasetValidationError("Incomplete or unexpected case membership")
    return {key: table.loc[table.case_id.isin(ids)].copy() for key, ids in split.items()}


def load_development(root=Path(".")):
    """Read only the development file and reject any out-of-partition cases."""
    split = json.loads((root / SPLIT).read_text())
    check_split(split)
    data = pd.read_csv(root / DERIVED / "development.csv")
    if set(data.case_id) != set(split["development"]):
        raise DatasetValidationError("Development case membership mismatch")
    return data


def prepare(root=Path(".")):
    raw = load_dataset(root / DEFAULT_DATA_PATH)
    validate_dataset(raw)
    check_units(pd.read_csv(root / DEFAULT_DATA_PATH.parent / "DATA_DICTIONARY.csv"))
    selected = extract_steady_states(raw).observations
    reference = (root / "data/processed/steady_state.csv").read_text(encoding="utf-8-sig")
    if len(selected) != 19 or selected.to_csv(index=False, float_format="%.12g",
                                              lineterminator="\n") != reference:
        raise DatasetValidationError("Selection differs from the frozen 19 observations")
    return partition(enrich(raw, selected), json.loads((root / SPLIT).read_text()))


def held_out_coverage(parts):
    development = parts["development"][list(INPUT_COLUMNS)]
    held = parts["held_out"]
    points = held[list(INPUT_COLUMNS)]
    coverage = held[["observation_id", "case_id", *INPUT_COLUMNS]].copy()
    coverage["inside_marginal_ranges"] = (
        points.ge(development.min()) & points.le(development.max())
    ).all(axis=1)
    coverage["inside_joint_hull"] = Delaunay(development.to_numpy()).find_simplex(
        points.to_numpy()) >= 0
    return coverage


def main():
    parts = prepare()
    coverage = held_out_coverage(parts)
    DERIVED.mkdir(parents=True, exist_ok=True)
    for name, frame in {**parts, "held_out_coverage": coverage}.items():
        frame.to_csv(DERIVED / f"{name}.csv", index=False, float_format="%.12g",
                     lineterminator="\n")
    print("Verified 19 steady observations and exported case partitions to", DERIVED)


if __name__ == "__main__":
    main()
