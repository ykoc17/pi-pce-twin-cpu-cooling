"""Development-only checks for isolated physical assumptions."""
import numpy as np
import pandas as pd
import pytest

from thermal_twin import cfd, m1, m0_report, verification as v
from thermal_twin.auxiliary import OUT,FIT,design
from thermal_twin.physical_report import NAMES,record,WINDOWS


@pytest.mark.parametrize("name,key,value",[
    ("M4","eta_Q",.8),("M1","air_heat_fraction",.5),("M4","air_heat_fraction",1.01),
    ("M4b","air_heat_fraction",-1),("M5","eta_Q",0),("M5","eta_Q",float("nan")),
    ("M6","contact_m2K_W",-1),("M6","contact_m2K_W",1),("M7","eta_Q",.93)])
def test_configuration(name,key,value):
    with pytest.raises(ValueError):
        cfd.configuration(name,physical={"effects":{key:value}})


def test_auxiliary_support_and_fold_isolation():
    cfg = cfd.configuration("M4")
    lo,hi = cfg["auxiliary"]["range_W"]
    for p in (lo-1,hi+1):
        with pytest.raises(ValueError,match="support"):
            m1.auxiliary_W(cfg,p)
    assert np.all(np.diff([m1.auxiliary_W(cfg,p) for p in np.linspace(lo,hi)])>0)
    d = pd.read_csv(OUT/"electrical.csv").set_index("observation_id")
    assert set(d.case_id)=={1,2,3,5}
    assert set(v.load(FIT)["windows"])==set(d.index[d.screen=="no apparent"])
    for key,fit in v.load(OUT/"fits.json").items():
        pop,model,case = key.rsplit("_",2)
        train = d.loc[fit["windows"]]
        if case!="None":
            assert int(case) not in train.case_id.values
        if pop=="screened":
            assert train.screen.eq("no apparent").all()
        coef = np.linalg.lstsq(design(train.total_cpu_power_W,model),
                               train.auxiliary_electrical_power_W,rcond=None)[0]
        np.testing.assert_allclose(coef,fit["coefficients"])


def test_contact_gate():
    meta = record("ss_0008","M6")["summary"]
    assert m0_report.quality(meta)["contact"]
    next(iter(meta["contact_checks"].values()))["law_error_K"]=.2
    assert not m0_report.quality(meta)["contact"]
    meta = record("ss_0008","M6")["summary"]
    next(iter(meta["contact_checks"].values()))["flux_error_W_m2"]=1
    assert not m0_report.quality(meta)["contact_flux"]
    meta["max_interface_jump_K"]["CPU1_to_Air"] = .1
    assert not m0_report.quality(meta)["contact"]


@pytest.mark.parametrize("sid",WINDOWS)
def test_completed_runs(sid):
    x = v.operating(sid)
    nominal = record(sid,"M1")["run"]["outputs"]
    for model in NAMES:
        study = record(sid,model)
        run,m = study["run"],study["summary"]
        assert run["job"]["variant"]==model and run["job"]["inputs"]==x
        assert run["partition"]=="development" and run["status"]=="success"
        assert all(m0_report.quality(m).values())
        cfg = cfd.configuration(model)
        assert cfg==run["job"]["configuration"]
        out = run["outputs"]
        for socket in ("CPU1_W","CPU2_W"):
            assert out[socket]==pytest.approx(x["P_W"]/18)
        eta = .85 if model=="M5" else 1.
        assert out["Q_server_m3_h"]==pytest.approx(x["Q_m3_h"]*eta/9)
        assert m["inputs"]["Q_m3_h"]==pytest.approx(x["Q_m3_h"])
        assert out["u_inlet_m_s"]==pytest.approx(eta*nominal["u_inlet_m_s"])
        assert out["inlet_kg_s"]==pytest.approx(eta*nominal["inlet_kg_s"])
        watts = 0.
        if model in ("M4","M4b","M7"):
            watts = .5*m1.auxiliary_W(cfg,x["P_W"])/9
            assert out["aux_air_W"]==pytest.approx(watts)
        assert out["net_out_W"]==pytest.approx(x["P_W"]/9+watts,rel=1e-5)
        if model=="M5":
            assert out["dp_Pa"]<nominal["dp_Pa"]
        else:
            assert out["dp_Pa"]==pytest.approx(nominal["dp_Pa"])
        if model in ("M6","M7"):
            assert len(m["contact_checks"])==2
            for contact in m["contact_checks"].values():
                assert contact["mean_jump_K"]>0
                assert contact["law_error_K"]<1e-6
                assert contact["flux_error_W_m2"]<1e-5
