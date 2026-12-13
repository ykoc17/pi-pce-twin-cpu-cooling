"""Regression checks against the supplied, frozen air experiment."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from thermal_twin import experimental as exp
from thermal_twin.data import DatasetValidationError, load_dataset
from thermal_twin.preprocessing import extract_steady_states

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def raw():
    return load_dataset(ROOT / exp.DEFAULT_DATA_PATH)


@pytest.fixture(scope="module")
def parts():
    return exp.prepare(ROOT)


def test_frozen_release(parts):
    for name, count in (("development", 15), ("held_out", 4)):
        assert len(parts[name]) == count
        saved = (ROOT / exp.DERIVED / f"{name}.csv").read_text()
        assert parts[name].to_csv(index=False, float_format="%.12g", lineterminator="\n") == saved
    all_rows = pd.concat(parts.values())
    assert all_rows.groupby("case_id").size().to_dict() == {1: 4, 2: 4, 3: 5, 4: 4, 5: 2}
    assert all_rows.observation_id.is_unique and all_rows.operating_period_id.is_unique
    assert all_rows.sample_count.sum() == 421
    assert set(exp.load_development(ROOT).case_id) == {1, 2, 3, 5}
    assert set(parts["held_out"].case_id) == {4}


def test_development_selection_independent_of_reserved_rows(raw, parts):
    dev = parts["development"]
    isolated = raw.loc[raw.case_id.isin(dev.case_id)]
    rerun = extract_steady_states(isolated).observations
    # Globally numbered identifiers shift when a whole case is absent.
    cols = rerun.columns.drop(["operating_period_id", "observation_id"])
    pd.testing.assert_frame_equal(rerun[cols], dev[cols].reset_index(drop=True))


def test_units_and_aggregation(raw, parts):
    row = parts["development"].iloc[0]
    interval = raw.loc[pd.to_datetime(raw.time_local).between(row.start_time, row.end_time)]
    assert len(interval) == row.sample_count == 11
    assert row[exp.FLOW] == pytest.approx(interval[exp.FLOW].mean())
    assert row.tunnel_airflow_m3_s == pytest.approx(row[exp.FLOW] / 3600)
    assert row[exp.AUX] == pytest.approx(interval[exp.SERVER].mean() - row[exp.POWER])
    assert row[exp.POWER] == pytest.approx(sum(row[c] for c in exp.CPU_POWERS))
    assert row[exp.FAN] == pytest.approx(interval[exp.FAN].mean())
    sensors = interval[list(exp.CPU_COLUMNS)]
    assert row[exp.TARGET_COLUMN] == pytest.approx(max(sensors.mean()))
    assert row[exp.TARGET_COLUMN] != pytest.approx(sensors.max(axis=1).mean())


def test_reject_wrong_unit():
    dictionary = pd.read_csv(ROOT / "data/raw/DATA_DICTIONARY.csv")
    dictionary.loc[dictionary.column == exp.FAN, "unit"] = "W"
    with pytest.raises(DatasetValidationError, match="unverified"):
        exp.check_units(dictionary)


@pytest.mark.parametrize("channel,value", [(exp.FLOW, np.nan), (exp.CPU_POWERS[0], -100)])
def test_bad_selected_channel(raw, parts, channel, value):
    one = parts["development"].iloc[:1]
    changed = raw.copy()
    changed.loc[pd.to_datetime(raw.time_local) == one.start_time.iloc[0], channel] = value
    with pytest.raises(DatasetValidationError):
        exp.enrich(changed, one)


def test_reject_leakage(parts, tmp_path):
    mixed = pd.concat(parts.values())
    bad = {"development": [1, 2, 3, 4, 5], "held_out": [4]}
    with pytest.raises(DatasetValidationError):
        exp.partition(mixed, bad)
    (tmp_path / exp.SPLIT.parent).mkdir(parents=True)
    (tmp_path / exp.SPLIT).write_text((ROOT / exp.SPLIT).read_text())
    (tmp_path / exp.DERIVED).mkdir(parents=True)
    mixed.to_csv(tmp_path / exp.DERIVED / "development.csv", index=False)
    with pytest.raises(DatasetValidationError):
        exp.load_development(tmp_path)


def test_joint_support(parts):
    coverage = exp.held_out_coverage(parts)
    assert coverage.inside_marginal_ranges.all()
    assert coverage.loc[coverage.inside_joint_hull, "observation_id"].tolist() == ["ss_0015"]
    assert coverage.to_csv(index=False, float_format="%.12g", lineterminator="\n") == (
        ROOT / exp.DERIVED / "held_out_coverage.csv").read_text()
