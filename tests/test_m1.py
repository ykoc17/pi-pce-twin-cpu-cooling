"""M1 exchange, configuration, audit and optional OpenFOAM commissioning."""
import os

import numpy as np
import pytest

from thermal_twin import cfd, m1, m0_report, verification


def test_m1_isolated():
    cfg = cfd.configuration("M1","medium",physical={"fin":{"F_m_inv":10}})
    assert cfg["iterations"]==1800
    assert "fin" not in cfd.configuration("M0")
    assert cfd.configuration("M1")["fin"]["F_m_inv"]==5
    with pytest.raises(ValueError):
        cfd.configuration("M0",physical={"fin":{"F_m_inv":5}})
    for k,v in (("H_W_m3K",0),("D_m2_inv",1e9),("F_m_inv",-1),("F_m_inv",np.nan)):
        with pytest.raises(ValueError):
            cfd.configuration("M1",physical={"fin":{k:v}})
    with pytest.raises(ValueError):
        cfd.configuration("M1",solver={"iterations":200,"write_interval":200})
    assert all(f"cellZone FinZone{i};" in m1.drag(cfg["fin"]) for i in (1,2))
    assert "COEFFICIENT" not in m1.exchange(cfg)


@pytest.mark.parametrize("sign",[-1,0,1])
def test_transfer_sign_and_conservation(sign):
    va,vb = np.array([1.,2.,3.])*1e-5,np.array([2.,1.])*1e-6
    ta,tb = np.array([300.,301.,302.]),np.array([315.,318.])
    ta,tb = (300+sign*(t-300) for t in (ta,tb))
    a,b = m1.transfer(15000,ta,tb,va,vb)
    assert a==pytest.approx(sign*15000*6e-5*(316-301-1/3))
    assert a+b==pytest.approx(0,abs=1e-10)
    shifted = m1.transfer(15000,ta+273.15,tb+273.15,va,vb)
    assert shifted==pytest.approx((a,b))


def test_guard_against_hidden_region_error():
    meta = dict(fin_exchange={},last100_residual=1e-9,dp_drift_Pa=0,outlet_drift_K=0,
                results=dict(dp_Pa=1,mass_error_fraction=0,energy_error_fraction=0),
                final_initial_residuals=dict(h=0),last_100_span_K=dict(cpu=0),
                regional_imbalance_W=dict(Air=1,SinkBase1=-1),
                interface_error_W=dict(contact=0),max_interface_jump_K=dict(contact=0))
    assert not m0_report.quality(meta)["regions"]
    meta.update(dp_drift_Pa=.1,last100_residual=.01)
    assert not m0_report.quality(meta)["pressure_stability"]
    assert not m0_report.quality(meta)["active_residuals"]


@pytest.mark.skipif(os.getenv("HEATWISE_M1_SMOKE")!="1", reason="Requires v2512 with wmake and gmsh")
def test_m1_smoke(tmp_path):
    x = verification.operating("ss_0008")
    x.pop("Q_m3_h")
    rec = cfd.run(**x,variant="M1",root=tmp_path)
    assert rec["status"]=="success"
    case = tmp_path/"diagnostic"/rec["config_hash"]/rec["run_id"]
    m = verification.load(case/"summary.json")
    for f in m["fin_exchange"].values():
        assert f["air_W"]>0
        assert f["air_W"]==pytest.approx(f["inferred_from_base_walls_W"],abs=.02)
    assert rec["run_id"]==cfd.run(**x,variant="M1",root=tmp_path)["run_id"]


def test_development_evidence():
    from thermal_twin.m1_study import cases, OUT
    from thermal_twin.verification import load
    verification.check_freeze()
    seen = {}
    for name,sid,level,changes in cases():
        record = load(OUT/(name+".json"))
        rec,m = record["run"],record["summary"]
        assert rec["status"]=="success" and rec["partition"]=="development"
        assert record["window"]==sid and sid in verification.WINDOWS
        assert rec["job"]["inputs"]==verification.operating(sid)
        assert rec["job"]["configuration"]==cfd.configuration("M1",level,dict(fin=changes))
        assert all(m0_report.quality(m).values())
        assert sum(m["integrated_sources_W"].values())==pytest.approx(m["inputs"]["P_W"]/9)
        for f in m["fin_exchange"].values():
            assert f["air_W"]==pytest.approx(-f["base_W"],abs=1e-8)
            assert f["air_W"]==pytest.approx(f["inferred_from_base_walls_W"],abs=.02)
        if not changes:
            prev = load(OUT/(name+"_checkpoint.json"))
            assert prev["run_id"]==rec["run_id"] and prev["accepted"]
            assert max(map(abs,prev["delta_K"].values()))<.1
        seen[name]=rec["outputs"]
    base = seen["ss_0012_coarse"]
    assert seen["low_H"]["T_max_C"]>base["T_max_C"]>seen["high_H"]["T_max_C"]
    for name in ("low_H","high_H"):
        assert seen[name]["dp_Pa"]==pytest.approx(base["dp_Pa"])
    for name in ("higher_D","higher_F"):
        assert seen[name]["dp_Pa"]>base["dp_Pa"]
