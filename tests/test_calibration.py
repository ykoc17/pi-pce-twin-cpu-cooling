"""Only the explicit development release and saved numerical results are used."""
import numpy as np
import pandas as pd
import pytest

from thermal_twin import calibration as c, calibration_runs as runs, verification as v


def test_weights_and_screen():
    d = c.dataset()
    assert len(d)==10 and set(d.case_id)=={1,2,3,5}
    assert d.classification.eq("no apparent").all()
    weights = c.weights(d).ravel()**2
    for case in d.case_id.unique():
        assert weights[d.case_id==case].sum()==pytest.approx(.125)


def test_solver_and_units():
    d = c.dataset()
    y = d[c.TARGET].to_numpy()
    values = np.stack([y+1.e5*(1/h-1/7100) for h in c.NODES])
    fit,history = c.estimate(d,c.NODES,values,"example")
    assert fit["H"]==pytest.approx(7100)
    assert fit["fitted_J"]<1e-10
    assert history[0]["H"]==pytest.approx(15000)
    shifted = d.copy()
    shifted[c.TARGET]+=273.15
    assert c.estimate(shifted,c.NODES,values+273.15,"kelvin")[0]["rounded"]==7100
    assert c.estimate(d,c.NODES,values-100,"limit")[0]["active_bound"]==-1
    with pytest.raises(ValueError):
        c.interpolate(4000,c.NODES,values)


def test_fail_closed(tmp_path,monkeypatch):
    monkeypatch.setattr(c,"GRID",tmp_path)
    with pytest.raises(FileNotFoundError):
        c.read_run("ss_0008",6500)
    monkeypatch.setattr(runs,"GRID",tmp_path)
    monkeypatch.setattr(runs.cfd,"run",lambda **kw:dict(run_id="bad",config_hash="failed",
                        status="failed",error="test",quality={}))
    runs.experiment(("ss_0008","coarse",6500))
    assert (tmp_path/"bad_failed.json").exists()
    assert not (tmp_path/"ss_0008_coarse_6500.json").exists()


def test_airflow_folds():
    d = c.dataset()
    for case in d.case_id.unique():
        q,fit = c.refit_air(case,d)
        assert set(fit["cases"])=={1,2,3,5}-{case}
        assert np.isfinite(q).all() and (q>0).all()


def test_evidence():
    d = c.dataset()
    info = v.load(c.OUT/"summary.json")
    h = info["H"]
    assert c.BOUNDS[0]<h<c.BOUNDS[1]
    direct = c.temperatures(d.index,h)
    np.testing.assert_allclose(np.sum(((direct-d[c.TARGET].to_numpy())*c.weights(d))**2),
                               info["verified_J"])
    assert info["max_interpolation_K"]<c.CFG["direct_check_K"]
    folds = v.load(c.OUT/"grouped_fits.json")
    for case,fold in folds.items():
        assert set(fold["train_windows"])==set(d.index[d.case_id!=int(case)])
        assert int(case) not in fold["airflow"]["cases"]
    records = pd.read_csv(c.OUT/"simulations.csv")
    assert records.run_id.is_unique and set(records.window)==set(d.index)
    assert records.energy_error_fraction.abs().max()<.001
    assert records.residual.max()<1e-5
    assert info["mesh_max_K"]<1 and info["mesh_max_fraction"]<.01
    assert abs(info["refit_with_check"]["H"]-h)<=c.CFG["resolution_W_m3K"]
    assert max(map(abs,info["contact_delta_K"].values()))<.1
    assert v.load(c.OUT/"candidate.json")["physical"]["fin"]["H_W_m3K"]==h
