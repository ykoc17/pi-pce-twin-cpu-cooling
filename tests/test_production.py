"""Production orchestration and released evidence, without solver execution."""
import gzip
import json
import numpy as np
import pandas as pd
import pytest
from thermal_twin import production_release as rel
from thermal_twin.production import s,gate,batch,DATA


def test_incremental_plan():
    design = batch.read_design(DATA/"train.csv")
    ids = s.verified()["pilot_ids"]
    manifest = {}
    for stage,n,count in [("A",50,40),("B",75,25),("C",100,25),("D",150,50)]:
        manifest = {row["sample_id"]:dict(status="success",sample=row) for row in design if row["sample_id"] in ids}
        todo = rel.prod.plan(stage,design,manifest,set(ids))
        assert len(todo)==count and set(todo).isdisjoint(ids)
        ids = ids+todo
        assert set(ids)=={row["sample_id"] for row in design[:n]}
    with pytest.raises(ValueError):
        rel.prod.plan("B",design,{},set())


def test_retry_and_cache_conflict():
    design = batch.read_design(DATA/"train.csv")
    m = {r["sample_id"]:dict(status="success",sample=r) for r in design[:50]}
    assert not rel.prod.plan("A",design,m,set(m))
    m["tr007"]["status"]="failed"
    assert rel.prod.plan("A",design,m,set(m)-{"tr007"})==["tr007"]
    m["tr001"]["sample"]=design[1]
    with pytest.raises(ValueError):
        rel.prod.plan("A",design,m,set(m))


def test_physical_gate():
    row = pd.read_csv(s.OUT/"pilot.csv").iloc[0].to_dict()
    assert row["T_max_C"]>100
    rel.admissible(row)
    for k in ("outlet_C","dp_Pa","inlet_kg_s","CPU2_max_C"):
        with pytest.raises(ValueError):
            rel.admissible(dict(row,**{k:-1}))


def test_previous_release_protection():
    old = pd.DataFrame(dict(sample_id=["a"],run_id=["r"],config_hash=["x"],sequence_index=[1],peak=[91.]))
    new = pd.concat([old,pd.DataFrame(dict(sample_id=["b"],run_id=["s"],config_hash=["y"],sequence_index=[2],peak=[99.]))],ignore_index=True)
    rel.preserve_prefix(old,new)
    with pytest.raises(ValueError):
        rel.preserve_prefix(old,pd.concat([old,old]))
    new.loc[0,"peak"]+=.1
    with pytest.raises(AssertionError):
        rel.preserve_prefix(old,new)


def test_published_stage_a():
    d = rel.read_release("A")
    rel.preserve_prefix(None,d)
    assert len(d)==50 and d.partition.eq("train").all() and d.training_stage.eq("A").all()
    design = pd.DataFrame(batch.read_design(DATA/"train.csv")).iloc[:50]
    pd.testing.assert_frame_equal(d[list(batch.COLUMNS)],design,check_exact=True)
    pilot = pd.read_csv(s.OUT/"pilot.csv")
    pd.testing.assert_frame_equal(d.loc[d.pilot,pilot.columns].reset_index(drop=True),pilot,check_exact=True)
    assert d.status.eq("success").all() and d.numerically_valid.all() and d.physically_admissible.all()
    assert d.thermal_limit_exceeded.isna().all()
    np.testing.assert_allclose(d.Q_predicted_m3_h,gate.sp.airflow_m3_h(d.S_fraction))
    np.testing.assert_allclose(d.CPU1_W+d.CPU2_W,d.P_W/9)
    np.testing.assert_allclose(d.T_max_C,np.maximum(d.CPU1_max_C,d.CPU2_max_C))
    assert d.max_residual_100.max()<1e-5
    assert d.mass_error_fraction.abs().max()<1e-5 and d.energy_error_fraction.abs().max()<.001
    with gzip.open(rel.ROOT/"A/records.json.gz","rt") as f:
        evidence=json.load(f)
    assert set(evidence)==set(d.sample_id)
    for row in d.itertuples():
        rec = evidence[row.sample_id]["run"]
        assert rec["config_hash"]==rel.cfd.digest(rec["job"])==row.config_hash
        assert rec["run_id"]==row.run_id and all(rec["quality"].values())
        assert rec["outputs"]["T_max_C"]==row.T_max_C


def test_release_hash_guard(tmp_path,monkeypatch):
    stage=tmp_path/"A"
    stage.mkdir()
    monkeypatch.setattr(rel,"ROOT",tmp_path)
    (stage/"train.csv").write_text("wrong")
    rel.cfd.save(stage/"release.json",dict(stage="A",n=50,sha256={"train.csv":"different"}))
    with pytest.raises(ValueError,match="drift"):
        rel.read_release("A")
