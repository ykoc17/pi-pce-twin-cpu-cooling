import numpy as np
import pandas as pd
import pytest

from thermal_twin import independent_report as report
from thermal_twin.sampling_report import extract


def test_partition_guard():
    with pytest.raises(ValueError,match="partition"):
        extract({"partition":"test"}, {}, {})


def test_paired_moment_decomposition():
    model = report.frozen.load_frozen()
    rows = report.moments(model,np.array([1.,3.]),np.array([2.,6.]))
    assert rows[0]["paired"] == 2
    assert rows[1]["paired"] == 3
    assert rows[2]["paired"] == 1
    for row in rows:
        assert row["paired"]+row["design"] == pytest.approx(row["total"])


def test_validation_release():
    frame, _ = report.read()
    rules = report.gate.load(report.frozen.BUNDLE/"criteria.json")
    assert len(frame)==frame.sample_id.nunique()==50
    assert frame.run_id.nunique()==50
    assert not set(frame.sample_id).intersection(report.frozen.verify()["sample_ids"])
    stored = pd.read_csv(report.OUT/"predictions.csv")
    for role, name in report.frozen.ROLES.items():
        pred,scores,signs,locations,checks = report.assess(report.frozen.load_frozen(role),frame,rules)
        assert [s["n"] for s in scores]==[50,10,10,10]
        assert sum(s["count"] for s in signs)==len(locations)
        np.testing.assert_allclose(pred,stored[name+"_C"],atol=1e-10,rtol=0)
        e = pred-frame.T_max_C
        assert scores[0]["under_K"]==pytest.approx(max(0.,-e.min()))
        assert scores[0]["rmse_K"]==pytest.approx(np.sqrt(np.mean(e**2)))
        assert checks==report.gate.load(report.OUT/"summary.json")["models"][name]["checks"]
