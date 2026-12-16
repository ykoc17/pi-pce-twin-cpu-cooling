"""Sequential input contract and archived pilot evidence. Never start CFD."""
import numpy as np
import pandas as pd
import pytest
from scipy.spatial.distance import cdist

from thermal_twin import sampling_v1 as s, sampling_report as r


def test_reproduction_and_prefix_quality():
    train,test,metrics,ids,separation = s.generate()
    lock = s.verified()
    assert ids==lock["pilot_ids"] and len(set(ids))==10
    assert set(ids)<=set(train.sample_id.iloc[:50])
    assert s.CFG["train_seed"]!=s.CFG["test_seed"]
    for part,frame in [("train",train),("test",test)]:
        path = s.DATA/(part+".csv")
        assert frame.to_csv(index=False)==path.read_text()
        assert tuple(frame.columns)==s.batch.COLUMNS
        x = r.unit(np.array([[row[c] for c in r.COLS] for row in s.batch.read_design(path)]))
        assert np.all((x>=0)&(x<=1))
        for n in (s.STAGES.values() if part=="train" else [50]):
            for col in x[:n].T:
                np.testing.assert_array_equal(np.sort(np.floor(n*col)),np.arange(n))
    assert set(train.sample_id).isdisjoint(test.sample_id)
    dist = cdist(r.unit(train[r.COLS].values),r.unit(test[r.COLS].values)).min()
    assert dist==pytest.approx(separation) and dist>0
    pd.testing.assert_frame_equal(pd.read_csv(s.OUT/"quality.csv"),metrics)


def test_reference_and_limits():
    dev = r.setpoint.load_development()[r.setpoint.X]
    np.testing.assert_allclose(s.BOUNDS,np.stack([dev.min(),dev.max()],axis=1))
    assert np.isfinite(r.setpoint.airflow_m3_h(s.BOUNDS[2])).all()
    assert r.thermal_flags(120,None)["thermal_limit_exceeded"] is None
    assert r.thermal_flags(120,100)["thermal_limit_exceeded"]
    assert not r.thermal_flags(90,100)["thermal_limit_exceeded"]
    b = r.budget(dict(elapsed_s=360))
    assert b.added.tolist()==[50,25,25,50]
    np.testing.assert_allclose(b.remaining_h,[.4,.65,.9,1.4])


def test_pilot_only(monkeypatch,tmp_path):
    seen = []
    def capture(design,**kw):
        seen.append((design,kw))
        return {}
    monkeypatch.setattr(s.batch,"batch",capture)
    monkeypatch.setattr(s,"OUT",tmp_path)
    monkeypatch.setattr(s.gate,"check",lambda:s.gate.load(s.gate.SPEC)["snapshot"])
    s.pilot()
    assert len(seen)==1
    design,opt = seen[0]
    assert opt["partition"]=="train" and opt["stage"]==50
    assert opt["ids"]==s.verified()["pilot_ids"]
    assert len(design)==150 and opt["options"]["physical"]["fin"]["H_W_m3K"]==6280


def test_archived_pilot():
    a = pd.read_csv(s.OUT/"pilot.csv")
    assert len(a)==10 and a.run_id.is_unique
    assert set(a.sample_id)==set(s.verified()["pilot_ids"])
    assert a.partition.eq("train").all() and a.training_stage.eq("A").all()
    assert a.sequence_index.between(1,50).all()
    assert a.numerically_valid.all() and a.status.eq("success").all()
    assert a.thermal_limit_exceeded.isna().all()
    np.testing.assert_allclose(a.Q_predicted_m3_h,r.setpoint.airflow_m3_h(a.S_fraction))
    np.testing.assert_allclose(a.Q_server_m3_h,a.u_inlet_m_s*a.inlet_area_m2*3600)
    np.testing.assert_allclose(a.CPU1_W+a.CPU2_W,a.P_W/9)
    np.testing.assert_allclose(a.T_max_C,np.maximum(a.CPU1_max_C,a.CPU2_max_C))
    assert a.energy_error_fraction.abs().max()<.001
    assert a.mass_error_fraction.abs().max()<1e-5
    assert a.max_residual_100.max()<1e-5
    schema = s.gate.load(s.SPEC.with_name("synthetic_schema_v1.json"))
    for group in ("identity","input_units","derived_units","diagnostic_units","flags","interpretation","nullable"):
        assert set(schema[group])<=set(a.columns)
    assert a.model_sha256.eq(s.cfd.digest(s.gate.SPEC.read_bytes())).all()
    np.testing.assert_allclose(a.delta_p_CFD_Pa,a.dp_Pa)
