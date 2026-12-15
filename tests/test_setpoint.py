import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from thermal_twin import setpoint as s


def test_frozen_windows_and_contract():
    config = json.loads(Path("configs/twin.json").read_text())
    assert config["inputs"] == s.X == [s.POWER, s.INLET, s.SETPOINT]
    assert config["input_units"] == list(s.INPUT_UNITS) == ["W", "degC", "fraction"]
    raw = s.load_dataset()
    parts, full, dev = s.prepare()
    assert len(full) == 19 and full.sample_count.sum() == 421
    assert len(dev) == 999 and set(dev.case_id) == {1, 2, 3, 5}
    assert set(parts["held_out"].case_id) == {4}
    for key, frame in parts.items():
        saved = pd.read_csv(config[key])
        pd.testing.assert_frame_equal(saved[frame.columns], frame.reset_index(drop=True))
        for row in frame.itertuples():
            samples = raw.loc[raw.time_local.between(row.start_time, row.end_time)]
            assert samples.case_id.eq(row.case_id).all()
            for col in [s.SETPOINT, *s.PRESSURES, s.FAN, s.FLOW]:
                assert getattr(row, col) == pytest.approx(samples[col].mean())
    bounds = json.loads((s.OUT/"domain.json").read_text())["bounds"]
    for key, frame in [("full_descriptive", full), ("development", parts["development"])]:
        for col in s.X:
            assert bounds[key][col] == pytest.approx(frame[col].agg(["min", "max"]).to_dict())
    raw.loc[raw.time_local.eq(full.start_time.iloc[0]), s.SETPOINT] = np.nan
    with pytest.raises(ValueError, match="ss_0001"):
        s.aggregate(raw, parts["development"].iloc[:1])


def test_serialized_mapping_and_case_isolation():
    _, _, dev = s.prepare()
    spec = json.loads((s.OUT / "model.json").read_text())
    fitted, _, folds, predictions = s.airflow.compare(dev, predictor=s.SETPOINT)
    assert fitted["selected"] == spec["selected"] == "power"
    assert set(folds.omitted_case) == {1, 2, 3, 5}
    assert spec["valid_S"] == [dev[s.SETPOINT].min(), dev[s.SETPOINT].max()]
    for key, model in fitted["models"].items():
        assert spec["models"][key]["coefficients"] == pytest.approx(model["coefficients"])
    grid = np.linspace(*spec["valid_S"])
    y = s.airflow_m3_h(grid)
    assert y.min() > 0 and np.all(np.diff(y) > 0)
    for x in [np.nan, 0, 1, 50]:
        with pytest.raises(ValueError):
            s.airflow_m3_h(x)
    mask = dev.case_id == 5
    dev.loc[mask, s.FLOW] += 5
    changed = s.airflow.compare(dev, predictor=s.SETPOINT)[-1]
    np.testing.assert_allclose(predictions.loc[mask,"power_oof_m3_h"], changed.loc[mask,"power_oof_m3_h"])
    old = pd.read_csv("results/airflow/predictions.csv")
    paired = pd.read_csv(s.OUT/"paired.csv")
    np.testing.assert_allclose(old.cube_root_oof_m3_h, paired.Q_F_oof)
    assert paired.time_local.equals(old.time_local)


def test_development_only_loader(tmp_path):
    (tmp_path / s.SPLIT.parent).mkdir(parents=True)
    (tmp_path / s.SPLIT).write_bytes(s.SPLIT.read_bytes())
    (tmp_path / s.DATA).mkdir(parents=True)
    data = s.load_development()
    assert len(data) == 15
    data.loc[0, "case_id"] = 4
    data.to_csv(tmp_path / s.DATA / "development.csv", index=False)
    with pytest.raises(ValueError):
        s.load_development(tmp_path)
