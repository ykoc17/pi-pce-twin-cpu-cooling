"""Small manifests exercise scheduling without creating a CFD training set."""
import csv
import json
import os
from pathlib import Path
from shutil import which

import pytest

from thermal_twin import cfd, cfd_batch as batch, m0, m0_report


def rows(n=75,offset=0):
    return [dict(sample_id=f"d{i}",P_W=400+i,T_inlet_C=30,S_fraction=0.6)
            for i in range(offset,offset+n)]


def test_interfaces():
    canonical = cfd.point(384.735294118,35.0088235294,S_fraction=0.607397058824)
    assert canonical["Q_m3_h"] == pytest.approx(242.8368894)
    direct = cfd.point(450,28,Q_m3_h=270)
    assert "S_fraction" not in direct
    grid = json.loads(Path("results/mesh/summary.json").read_text())["levels"]["coarse"]
    result = m0.physical_inputs(**dict(power=direct["P_W"],inlet=28,flow=270,grid=grid))
    assert result["T_K"] == pytest.approx(301.15)
    assert result["Q_server_m3_h"] == 30
    assert result["velocity_m_s"] == pytest.approx(30/3600/0.006604)
    for r,q in result["source_W_m3"].items():
        assert q*result["volume_m3"][r] == pytest.approx(25)


@pytest.mark.parametrize("bad",[
    dict(P_W=0),dict(P_W=-1),dict(P_W=True),dict(P_W=float("nan")),dict(T_inlet_C=308),
    dict(S_fraction=50),dict(S_fraction=0.42),dict(S_fraction=0.92),
    dict(Q_m3_h=270),dict(S_fraction=None,Q_m3_h=-10),dict(S_fraction=None),
])
def test_bad_inputs(bad):
    with pytest.raises(ValueError):
        cfd.point(**(dict(P_W=500,T_inlet_C=30,S_fraction=.6)|bad))


@pytest.mark.parametrize("bad",[
    dict(variant="M9"),dict(mesh_level="huge"),dict(physical={"air":{"mu":0}}),
    dict(physical={"CPU":{"Cp":700}}),dict(physical={"alpha":0.4}),
    dict(solver={"iterations":105}),dict(solver={"write_interval":0}),
    dict(solver={"iterations":True}),dict(solver={"silent":True}),
])
def test_bad_config(bad):
    with pytest.raises(ValueError):
        cfd.configuration(**bad)


@pytest.fixture
def fake(monkeypatch):
    calls = []
    def execute(folder,job):
        calls.append(folder)
        (folder/"case").mkdir()
        (folder/"case/history.csv").touch()
        (folder/"case/solver.log").touch()
        return dict(inputs=dict(velocity_m_s=1.,Q_server_m3_h=27.,Re=4400),
                    integrated_sources_W=dict(CPU1=25.,CPU2=25.),temperatures={"T_max_C":100.},results={"mass_error_fraction":0.,
                    "energy_error_fraction":0.},solver_wall_s=1.,regional_imbalance_W={"Air":0.},
                    interface_error_W={"pair":0.},max_interface_jump_K={"pair":0.},
                    last_100_span_K={"peak":0.},final_initial_residuals={"h":1e-8})
    monkeypatch.setattr(cfd,"execute",execute)
    monkeypatch.setattr(cfd,"version",lambda:"v2512-test")
    return calls


def test_retry_cache_and_provenance(tmp_path,fake,monkeypatch):
    opts = dict(P_W=500,T_inlet_C=35,S_fraction=.6,root=tmp_path)
    def fail(folder,job):
        raise RuntimeError("controlled failure")
    with monkeypatch.context() as patch:
        patch.setattr(cfd,"execute",fail)
        failed = cfd.run(**opts)
    assert failed["status"]=="failed" and "controlled failure" in failed["error"]
    good = cfd.run(**opts)
    assert good["status"]=="success" and good["run_id"]!=failed["run_id"]
    assert cfd.run(**opts)==good and len(fake)==1
    assert cfd.run(**opts,physical={"CPU":{"kappa":100}})["config_hash"]!=good["config_hash"]
    assert cfd.run(**opts,mesh_level="medium")["run_id"]!=good["run_id"]
    updated = tmp_path/"mapping.json"
    updated.write_bytes(cfd.MAPPING.read_bytes()+b"\n")
    monkeypatch.setattr(cfd,"MAPPING",updated)
    assert cfd.run(**opts)["config_hash"]!=good["config_hash"]
    assert len(list(tmp_path.rglob("failure.log")))==1
    assert cfd.run(P_W=500,T_inlet_C=30,Q_m3_h=250,root=tmp_path)["job"]["mapping_sha256"] is None


def test_incremental(tmp_path,fake):
    options = dict(dataset="trial",partition="train",options={},root=tmp_path)
    design = rows()
    a = batch.batch(design[:50],stage=50,ids=["d0","d1"],**options)
    b = batch.batch(design,stage=75,ids=["d0","d50"],**options)
    assert b["d0"]["run_id"]==a["d0"]["run_id"] and len(fake)==3
    folder = tmp_path/"datasets/trial"
    with (folder/"train/samples.csv").open() as stream:
        samples = list(csv.DictReader(stream))
    assert [r["stage"] for r in samples]==["50","50","75"]
    options["partition"]="test"
    with pytest.raises(ValueError,match="leakage"):
        batch.batch([dict(r,sample_id="other"+r["sample_id"]) for r in design[:50]],
                    stage=50,ids=["otherd0"],**options)
    batch.batch(rows(50,100),stage=50,ids=["d100"],**options)
    with (folder/"test/samples.csv").open() as stream:
        assert [row["sample_id"] for row in csv.DictReader(stream)] == ["d100"]
    with (folder/"train/samples.csv").open() as stream:
        assert list(csv.DictReader(stream)) == samples


def test_subset_guard(tmp_path,fake):
    opts = dict(dataset="trial",partition="train",options={},root=tmp_path,stage=50)
    with pytest.raises(ValueError):
        batch.batch(rows(),ids=["d50"],**opts)
    with pytest.raises(ValueError):
        batch.parallelism(3,"coarse")
    assert not fake


def test_nonconverged(tmp_path,fake,monkeypatch):
    execute = cfd.execute
    def unstable(folder,job):
        return dict(execute(folder,job),last_100_span_K={"T":5.})
    monkeypatch.setattr(cfd,"execute",unstable)
    r = batch.batch(rows(),dataset="retry",partition="train",stage=50,
                    options={},root=tmp_path,ids=["d0"])
    assert r["d0"]["status"]=="failed" and not r["d0"]["quality"]["thermal_stationarity"]
    assert not list(tmp_path.rglob("samples.csv"))


@pytest.mark.skipif(os.environ.get("HEATWISE_CFD_SMOKE")!="1",
                    reason="Set HEATWISE_CFD_SMOKE=1 to run or recheck real development CFD")
def test_real_cfd():
    assert which(cfd.SOLVER)
    cfg = batch.load(batch.CONFIG)
    design = batch.development(cfg.pop("development_ids"))
    cfg.pop("workers")
    opts = dict(dataset="M0-smoke",partition="development",stage=len(design),options=cfg)
    records = batch.batch(design,**opts)
    for result in records.values():
        assert result["status"]=="success" and all(result["quality"].values())
        folder = cfd.ROOT/"development"/result["config_hash"]/result["run_id"]
        fields = m0_report.report(folder/"case",folder,batch=True)
        m0_report.check_balance(fields)
        assert fields["temperatures"]["T_max_C"]==result["outputs"]["T_max_C"]
        assert sum(fields["integrated_sources_W"].values())==pytest.approx(result["sample"]["P_W"]/9)


def test_interrupted_and_locked(tmp_path,fake):
    kwargs = dict(P_W=500,T_inlet_C=30,S_fraction=.6,root=tmp_path)
    r = cfd.run(**kwargs)
    directory = tmp_path/"diagnostic"/r["config_hash"]
    path = directory/r["run_id"]/"run.json"
    cfd.save(path,dict(r,status="running"))
    with cfd.lock(directory):
        cfd.reconcile("diagnostic",tmp_path)
        assert batch.load(path)["status"]=="running"
    cfd.reconcile("diagnostic",tmp_path)
    assert batch.load(path)["status"]=="interrupted"
    assert cfd.run(**kwargs)["run_id"]!=r["run_id"]


def test_recovery_requires_identical_dictionaries(tmp_path):
    job = dict(inputs={},variant="M0",solver="example",solver_version="test",
               mapping_sha256=None,mesh_id="coarse",configuration={"iterations":200})
    old = tmp_path/"dev/old/first"
    new = tmp_path/"dev/new/second"
    for folder in (old,new):
        (folder/"case/system").mkdir(parents=True)
    cfd.save(old/"run.json",dict(status="interrupted",job=job,run_id="first",config_hash="old"))
    (old/"case/200").mkdir()
    (old/"case/postProcessing").mkdir()
    (old/"case/runtime_s").write_text("1")
    (old/"case/solver.log").write_text("End\n")
    (old/"case/system/controlDict").write_text("unchanged")
    assert not cfd.matching_solution(new,job)
    (new/"case/system/controlDict").write_text("unchanged")
    assert cfd.matching_solution(new,job)
    assert batch.load(new/"reuse.json")["source_run_id"]=="first"


def test_serialization_and_parallel_deduplication(tmp_path,fake,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import numpy as np
    execute = cfd.execute
    def numeric(folder,job):
        r = execute(folder,job)
        r["results"]["mass_error_fraction"] = np.float64(1e-10)
        return r
    monkeypatch.setattr(cfd,"execute",numeric)
    def submit(_):
        return cfd.run(P_W=500,T_inlet_C=35,S_fraction=.6,root=tmp_path)
    with ThreadPoolExecutor(2) as pool:
        a,b = list(pool.map(submit,range(2)))
    assert a["quality"]["mass"] is True and a==b and len(fake)==1


def test_unit_header_and_configuration(tmp_path):
    csv_file = tmp_path/"sample.csv"
    csv_file.write_text("sample_id,P_kW,T_inlet_C,S_percent\na,1,25,60\n")
    with pytest.raises(ValueError):
        batch.read_design(csv_file)
    assert cfd.configuration(solver={"field_tolerance":1e-10})["field_tolerance"]==1e-10
    with pytest.raises(ValueError):
        cfd.configuration(solver={"relative_tolerance":1.1})
