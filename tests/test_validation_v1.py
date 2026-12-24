"""Validation evidence integrity. Never use these scores for model selection."""
import numpy as np
import pandas as pd
import pytest

from thermal_twin import validation_v1 as g


def test_statistics():
    a = g.stats([1,2,3,4],[0,2,5,4])
    assert a["r2"]==pytest.approx(0)
    assert a["rmse"]==pytest.approx(np.sqrt(1.25))
    assert a["nrmse_pct"]==pytest.approx(100*np.sqrt(1.25)/3)
    assert (a["max_abs"],a["under"],a["bias"],a["mae"])==(2,1,.25,.75)
    assert g.stats([],[])=={"n":0}
    assert g.stats([1],[2])["nrmse_pct"] is None
    assert g.stats([1,2,3],[1,2,3])["r2"] is None
    assert g.stats([2],[3])["under"]==0
    with pytest.raises(ValueError):
        g.stats([1],[np.nan])


def test_frozen_protocol(tmp_path,monkeypatch):
    s = g.load(g.SPEC)["snapshot"]
    assert s["windows"]==list(g.design().index)
    assert set(s["mapping"]["development_cases"])=={1,2,3,5}
    assert set(s["candidate"]["windows"]).isdisjoint(s["windows"])
    assert s["model"]["configuration"]["fin"]["H_W_m3K"]==6280
    assert g.cfd.digest(g.SPEC.read_bytes())==g.SPEC.with_suffix(".sha256").read_text().strip()
    assert s["hashes"]["validation_v1.py"]==g.cfd.digest(g.Path(g.__file__).read_bytes())
    path = tmp_path/"tamper.json"
    path.write_text("{}")
    path.with_suffix(".sha256").write_text("wrong")
    monkeypatch.setattr(g,"SPEC",path)
    with pytest.raises(ValueError,match="digest"):
        g.check()


def test_prescribed_and_diagnostic():
    from scripts.checkpoints import archived_path
    manifest = g.load(g.OUT/"manifest.json")
    for path,sha in manifest["hashes"].items():
        assert g.cfd.digest(archived_path(path).read_bytes())==sha
    a,b = [pd.read_csv(g.OUT/(mode+".csv")) for mode in g.MODES]
    assert set(a.run_id).isdisjoint(b.run_id)
    for d in (a,b):
        assert list(d[g.ID])==g.IDS and d.case_id.eq(4).all()
        np.testing.assert_allclose(d.T_max_C,np.maximum(d.CPU1_max_C,d.CPU2_max_C))
        np.testing.assert_allclose(d.peak_error_K,d.T_max_C-d[g.sp.TARGET_COLUMN],atol=1e-8)
        np.testing.assert_allclose(18*d.CPU1_W,d.P_W)
        np.testing.assert_allclose(d.CPU1_W,d.CPU2_W)
        for sid in g.IDS:
            rec = g.load(g.OUT/d["mode"].iloc[0]/(sid+".json"))
            assert all(rec["quality"].values()) and rec["status"]=="success"
    np.testing.assert_allclose(a.Q_m3_h,g.sp.airflow_m3_h(a.S_fraction))
    np.testing.assert_allclose(b.Q_m3_h,b[g.sp.FLOW])
    assert b.S_fraction.isna().all()
    scores = pd.read_csv(g.OUT/"metrics.csv")
    rebuilt = g.scores(pd.concat([a,b]))
    pd.testing.assert_frame_equal(scores,rebuilt,check_dtype=False,atol=1e-6)
