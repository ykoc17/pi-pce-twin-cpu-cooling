import json

import numpy as np
import pandas as pd
import pytest

from thermal_twin import airflow as af


def test_development_only_and_reproduction():
    data, audit = af.measurements()
    assert data.groupby("case_id").size().to_dict() == {1: 249, 2: 304, 3: 237, 5: 209}
    assert audit["invalid_pairs"] == audit["repeated_times"] == 0
    model, metrics, folds, predictions = af.compare(data)
    saved = json.loads((af.OUTPUT / "model.json").read_text())
    assert model["selected"] == saved["selected"] == "cube_root"
    assert len(folds) == 16 and len(metrics) == 8
    for name in af.FORMULAS:
        expected = saved["models"][name]
        assert expected["positive"] and expected["increasing"]
        assert model["models"][name]["coefficients"] == pytest.approx(expected["coefficients"])
        subset = folds[folds.model == name]
        assert subset.RMSE.mean() == pytest.approx(expected["mean_case_RMSE"])
        assert subset.n.sum() == len(data)
        assert np.isfinite(predictions[name + "_oof_m3_h"]).all()
    assert not folds.query("model=='quadratic' and omitted_case==5").increasing.item()


def test_excluded_case_cannot_change_its_fold_prediction():
    data, _ = af.measurements()
    mask = data.case_id == 5
    original = af.compare(data)[-1]
    data.loc[mask, af.FLOW] += 12
    changed = af.compare(data)[-1]
    for name in af.FORMULAS:
        col = name + "_oof_m3_h"
        np.testing.assert_array_equal(original.loc[mask, col], changed.loc[mask, col])


def test_evaluator_domain_and_measured_flow_preservation():
    grid = np.linspace(.120, .766, 501)
    q = af.airflow_m3_h(grid)
    assert q.min() > 0 and np.all(np.diff(q) > 0)
    assert af.airflow_m3_h(.12) == pytest.approx(q[0])
    for invalid in [np.nan, np.inf, -.2, 0, .119, .767]:
        with pytest.raises(ValueError):
            af.airflow_m3_h(invalid)
    table = pd.read_csv("data/derived/development_airflow.csv")
    original = af.load_development()
    pd.testing.assert_frame_equal(original, table[original.columns])
    np.testing.assert_allclose(table[af.PREDICTED], af.airflow_m3_h(table[af.FAN]))
    assert table["oof_" + af.PREDICTED].notna().all()
