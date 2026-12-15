import pandas as pd
import pytest

from thermal_twin.verification_report import costs, refinement, richardson
from thermal_twin.verification import WINDOWS, operating


def test_extrapolation():
    e = richardson([24,22,21],.001)
    assert e["p"]==1 and e["limit"]==20
    assert e["fine_GCI_pct"] == pytest.approx(125/21)
    for seq in ([22,23,21],[25,24,21],[25,21,20],[23,21,21.00001],[22,22,22]):
        assert "fine_GCI_pct" not in richardson(seq,.001)


def test_rise_and_absolute_limits():
    a = dict(window="a",mesh="medium",rise_K=50,dp_Pa=1,outlet_C=30,accepted=True)
    b = dict(a,mesh="fine")
    assert refinement(a,b)["accepted"]
    assert not refinement(dict(a,rise_K=50.75),b)["accepted"]
    assert not refinement(dict(a,rise_K=202),dict(b,rise_K=201-0.1))["accepted"]
    assert not refinement(a,dict(b,accepted=False))["accepted"]


def test_increments_are_separate_batches():
    jobs = pd.DataFrame([dict(workers=n,elapsed_s=t,wall_s=t,accepted=True,rss_MiB=50,cpu_s=t)
                         for n,t in ((1,60),(2,70),(4,95)) for _ in range(n)])
    out = costs(jobs).set_index("workers")
    assert out.loc[4,"train75_test50_h"] == pytest.approx((19+13)*95/3600)
    assert out.loc[2,"additional25_h"] == pytest.approx(13*70/3600)
    assert out.loc[2,"speedup"] == pytest.approx(120/70)


def test_external_inputs():
    for sid in WINDOWS:
        d=operating(sid)
        assert operating(sid,{"P_W":d["P_W"]*1.1})["Q_m3_h"]==d["Q_m3_h"]
        assert operating(sid,{"S_fraction":d["S_fraction"]+.01})["Q_m3_h"]>d["Q_m3_h"]


def test_unresolved_sequence_has_no_gci():
    from thermal_twin.verification_report import LEVELS, QOIS, estimates
    data = {}
    for sid in WINDOWS:
        for i,level in enumerate(LEVELS):
            data[sid,level] = dict.fromkeys(QOIS, [24.,22.,21.][i])
            data[sid,level].update(T_inlet_C=10.,accepted=True,span_K=.0001,
                                   socket_drift_K=.001,dp_drift_Pa=.0001,outlet_drift_K=.0001)
    assert all(r["reason"]=="conditional" for r in estimates(data))
    data[WINDOWS[1],"fine"]["accepted"] = False
    assert all("fine_GCI_pct" not in r and "limit" not in r for r in estimates(data))


def test_freeze():
    from thermal_twin.verification import LOCK, load, check_freeze
    check_freeze()
    cfg=load(LOCK)
    assert not cfg["production_approved"]
    assert cfg["mesh_level"]=="medium" and cfg["variant"]=="M0"
