import json

import numpy as np
import pandas as pd
import pytest

from thermal_twin import relationships as study


@pytest.fixture(scope="module")
def data():
    return study.tables()


def test_measurement_scope_and_split_conservation(data):
    raw, steady = data
    assert set(raw.case_id) == set(steady.case_id) == {1, 2, 3, 5}
    assert (len(raw), raw.alpha.count(), len(steady)) == (999, 984, 15)
    assert raw[study.SHARES].count().sum() == 8976
    missing = raw.loc[raw.alpha.isna()]
    assert missing.alpha_srv8.isna().all() and missing.alpha_srv1.notna().all()
    assert steady.alpha.between(0, 1).all()
    for share, actual in [(steady.alpha, steady.cpu1_representative_W),
                          (1-steady.alpha, steady.cpu2_representative_W)]:
        np.testing.assert_allclose(share * steady[study.POWER] / 9, actual)
    np.testing.assert_allclose(steady[study.AUX], steady[study.SERVER] - steady[study.POWER])
    np.testing.assert_allclose(steady[study.AUX] - steady.air_heat_minus_cpu_W,
                               steady.meter_minus_air_heat_W)


@pytest.mark.parametrize("target", study.SPECS)
def test_fold_isolation_and_saved_estimates(data, target):
    raw, steady = data
    table = raw if target == study.SETPOINT else steady
    models, scores, predictions = study.compare(table, target)
    saved = json.loads((study.OUT / "models.json").read_text())["candidates"][target]
    for key in models:
        assert models[key]["coefficients"] == pytest.approx(saved[key]["coefficients"])
        folds = scores[(scores.model == key) & (scores["sample"] == "fold")]
        assert folds.n.sum() == len(table)
        assert folds.RMSE.mean() == pytest.approx(saved[key]["mean_case_RMSE"])
    changed = table.copy()
    changed.loc[changed.case_id == 5, target] += .01
    altered = study.compare(changed, target)[2]
    pd.testing.assert_series_equal(predictions.query("case_id==5").oof,
                                   altered.query("case_id==5").oof)


def test_control_association_and_electrical_candidates(data):
    _, steady = data
    s = study.fan_setpoint_fraction(np.linspace(.12, .766))
    assert np.all(np.diff(s) > 0) and 0 < s.min() < s.max() < 1
    for invalid in [np.nan, 0, .8]:
        with pytest.raises(ValueError):
            study.fan_setpoint_fraction(invalid)
    for candidate in ("linear", "quadratic"):
        y = study.auxiliary_electrical_candidate_W(steady[study.POWER], candidate=candidate)
        expected = study._fit_predict(steady, steady, study.AUX, candidate)[1]
        np.testing.assert_allclose(y, expected)
        with pytest.raises(ValueError):
            study.auxiliary_electrical_candidate_W(0, candidate=candidate)
