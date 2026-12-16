"""Only the explicit development release and saved CFD records are required."""
from copy import deepcopy

import numpy as np
import pytest

from thermal_twin import cfd, m0, m0_report, m1, power_split as ps, verification as v
from thermal_twin.split_study import MODELS, PAIRS


def test_screened_fit_and_case_isolation():
    d,pairs = ps.observations()
    clean = d[d.classification=="no apparent"]
    assert len(d)==15 and len(clean)==10 and len(pairs)==135
    assert set(d.case_id)=={1,2,3,5}
    assert ps.fit(clean)==v.load(ps.CONFIG)
    pred,folds = ps.cv(clean)
    for case,model in folds.items():
        assert int(case) not in model["cases"]
        assert set(model["windows"]).isdisjoint(clean[clean.case_id==int(case)].index)
    changed = clean.copy()
    changed.loc[changed.case_id==3,"alpha"] = .9
    perturbed,_ = ps.cv(changed)
    np.testing.assert_array_equal(pred.loc[pred.case_id==3,"predicted"],
                                  perturbed.loc[perturbed.case_id==3,"predicted"])


@pytest.mark.parametrize("name",["M2","M3"])
def test_split_support_and_conservation(name):
    split = cfd.configuration(name)["split"]
    lo,hi = split["range_W"]
    for p in (lo-1,hi+1):
        with pytest.raises(ValueError,match="support"):
            m1.share(split,p)
    mesh = dict(openings_m2=dict(inlet=.006604),
                regions=dict(CPU1=dict(volume_m3=2e-5),CPU2=dict(volume_m3=3e-5)))
    data = m0.physical_inputs(1000,35,250,mesh)
    before = deepcopy(data)
    a = m1.share(split,1000)
    m1.distribute(data,a)
    assert data["velocity_m_s"]==before["velocity_m_s"]
    assert "P_cpu_W" not in data
    assert sum(data["socket_W"].values())==pytest.approx(1000/9)
    for r,f in (("CPU1",a),("CPU2",1-a)):
        assert data["source_W_m3"][r]*data["volume_m3"][r]==pytest.approx(f*1000/9)
    assert "split" not in cfd.configuration("M1")


def test_diagnostic_boundary():
    for a in (None,0,1,-1,np.nan,True):
        with pytest.raises(ValueError):
            cfd.configuration("measured_split",physical=dict(measured_alpha=a))
    for name in ("M0","M1","M2","M3"):
        with pytest.raises(ValueError):
            cfd.configuration(name,physical=dict(measured_alpha=.51))
    for partition in ("train","test"):
        with pytest.raises(ValueError,match="diagnostics"):
            cfd.run(P_W=500,T_inlet_C=30,S_fraction=.6,variant="measured_split",
                    physical=dict(measured_alpha=.51),partition=partition)


def test_paired_runs():
    d,_ = ps.observations()
    for sid,level in PAIRS:
        obs = d.loc[sid]
        baseline = None
        for model in MODELS:
            bundle = v.load(ps.OUT/"runs"/f"{sid}_{level}_{model}.json")
            rec,m = bundle["run"],bundle["summary"]
            assert rec["status"]=="success" and rec["job"]["variant"]==model
            assert rec["job"]["inputs"]==v.operating(sid)
            assert all(rec["quality"].values()) and all(m0_report.quality(m).values())
            out = rec["outputs"]
            assert out["prescribed_power_scenario"]==("equal_fixed" if model=="M1" else model)
            if model=="M1":
                baseline = out
                a = .5
            elif model=="measured_split":
                a = obs.alpha
            else:
                fit = v.load(ps.CONFIG)[model]
                a = fit["alpha"] if model=="M2" else fit["offset"]+fit["per_W"]*obs[ps.P]
            assert out["CPU1_W"]==pytest.approx(obs[ps.P]*a/9)
            assert out["CPU2_W"]==pytest.approx(obs[ps.P]*(1-a)/9)
            assert out["dp_Pa"]==pytest.approx(baseline["dp_Pa"])
            assert out["outlet_C"]==pytest.approx(baseline["outlet_C"],abs=1e-5)
