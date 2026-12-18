"""Re-audit native solver evidence and publish immutable cumulative training releases."""
import gzip
import json
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np
import pandas as pd

from thermal_twin import cfd, m0_report as fields, production as prod
from thermal_twin.production import s, gate, batch, report, BASE, ROOT, STAGES, DATA, LOG

SCHEMA = Path("configs/experiments/synthetic_schema_v1.json")
OUT = Path("results/production_v1")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def admissible(r):
    vals = [r[k] for k in ("CPU1_max_C","CPU2_max_C","CPU1_volAverage_C","CPU2_volAverage_C",
                            "T_max_C","outlet_C","inlet_kg_s","outlet_kg_s","runtime_s","dp_Pa")]
    require(np.isfinite(vals).all(),"Non-finite CFD outputs")
    require(min(vals[-4:])>0,"Check flow, pressure and timing")
    require(r["T_inlet_C"]<r["outlet_C"]<r["T_max_C"],"Check thermal ordering")
    for cpu in ("CPU1","CPU2"):
        require(r["T_inlet_C"]<r[cpu+"_volAverage_C"]<=r[cpu+"_max_C"]+1e-8,"Check CPU temperature")
    require(r["T_max_C"]==max(vals[:2]),"Peak mismatch")
    # No upper-temperature filter. Engineering limits do not govern solver quality.


def audit(row,entry,snap, *, partition="train"):
    r = report.extract(row,entry,snap,partition=partition)
    require(r["numerically_valid"],f"Rejected run {row['sample_id']}")
    admissible(r)
    folder = cfd.ROOT/partition/r["config_hash"]/r["run_id"]
    flow_id = gate.load(folder/"flow.json")["id"]
    flow = cfd.ROOT/partition/"flows"/flow_id
    case = folder/"case"
    meta = gate.load(folder/"summary.json")
    inputs = meta["inputs"]
    require(inputs["P_W"]==r["P_W"] and inputs["T_inlet_C"]==r["T_inlet_C"] and
            inputs["S"]==r["S_fraction"],"Rendered inputs changed")
    require(meta["flow_steps"]==1200 and meta["config"]["iterations"]==160,"Incorrect iteration budget")
    require(len(pd.read_csv(folder/"flow_history.csv"))==1200,"Incomplete flow history")
    hist = pd.read_csv(case/"history.csv")
    require(np.array_equal(hist.iteration,np.arange(1,161)),"Incomplete thermal history")
    cfg = snap["model"]["configuration"]
    last = case/"160"
    power = fields.sources(case,inputs,last)
    for cpu,w in power.items():
        t = fields.read_value(last/cpu/"T")-273.15
        np.testing.assert_allclose([w,t.max(),hist[cpu+"_max_C"].iloc[-1]],
                                   [r["P_W"]/18,r[cpu+"_max_C"],r[cpu+"_max_C"]],rtol=1e-9)
    patches = fields.geometry(case,"Air")[1]
    measured = fields.transport(last/"Air",patches,inputs,cfg["air"])
    for key,value in measured.items():
        np.testing.assert_allclose(value,r[key],atol=1e-10)
    np.testing.assert_allclose([inputs["T_K"],inputs["Q_m3_h"],patches["inlet"][1].sum(),
                                r["inlet_kg_s"],r["net_out_W"]],
                               [r["T_inlet_C"]+273.15,r["Q_predicted_m3_h"],r["inlet_area_m2"],
                                cfg["air"]["rho"]*r["Q_server_m3_h"]/3600,sum(power.values())],
                               rtol=1e-5)
    fins = meta["fin_exchange"]
    require(len(fins)==2 and all(v["air_W"]>0 and abs(v["air_W"]+v["base_W"])<1e-8
                                 for v in fins.values()),"Fin exchange imbalance")
    require((flow/"solver.log").is_file() and (flow/"1200/Air/phi").is_file(),"Missing flow provenance")
    r.update(flow_id=flow_id,flow_steps=meta["flow_steps"],energy_steps=len(hist),
             source_error_W=sum(power.values())-r["P_W"]/9,peak_rise_K=r["T_max_C"]-r["T_inlet_C"],
             outlet_drift_K=meta["outlet_drift_K"],physically_admissible=True)
    return r,dict(run=gate.load(folder/"run.json"),summary=meta,flow_id=flow_id,
                  attempts=entry["attempts"],logs={str(p.relative_to(cfd.ROOT)):cfd.digest(p.read_bytes())
                              for p in (case/"solver.log",flow/"solver.log",case/"history.csv",folder/"flow_history.csv")})


def read_release(stage):
    root = ROOT/stage
    meta = gate.load(root/"release.json")
    require(meta["stage"]==stage and meta["n"]==STAGES[stage],"Release stage mismatch")
    for name,digest in meta["sha256"].items():
        require(cfd.digest((root/name).read_bytes())==digest,f"Release drift {name}")
    return pd.read_csv(root/"train.csv")


def preserve_prefix(old,new):
    require(new.sample_id.is_unique and new.run_id.is_unique and new.config_hash.is_unique,"Duplicate observations")
    require(np.array_equal(new.sequence_index,np.arange(1,len(new)+1)),"Sequence is not a prefix")
    if old is not None:
        pd.testing.assert_frame_equal(old,new.iloc[:len(old)].reset_index(drop=True),check_exact=True)


def publish(stage):
    s.verified()
    snap = gate.check()
    target = ROOT/stage
    if target.exists():
        return read_release(stage)
    design = batch.read_design(DATA/"train.csv")
    index = list(STAGES).index(stage)
    prior = list(STAGES)[index-1] if index else None
    old = read_release(prior) if prior else None
    manifest,accepted = prod.verify_existing(stage,design,snap)
    require(len(accepted)==STAGES[stage],"Review missing or failed runs before publication")
    inputs = report.support(pd.DataFrame(design)).iloc[:STAGES[stage]]
    rows,evidence,failed = [],{},[]
    for row in inputs.to_dict("records"):
        sid = row["sample_id"]
        entry = manifest[sid]
        obj,record = audit(row,entry,snap)
        rows.append(obj)
        evidence[sid] = record
        for path in (cfd.ROOT/"train"/entry["config_hash"]).glob("*/run.json"):
            attempt = gate.load(path)
            if attempt["status"]!="success":
                failed.append(dict(sample_id=sid,attempt=attempt))
    frame = pd.DataFrame(rows)
    ROOT.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        dest = Path(temp)/"bundle"
        dest.mkdir()
        frame.to_csv(dest/"train.csv",index=False)
        fresh = pd.read_csv(dest/"train.csv")
        preserve_prefix(old,fresh)
        inputs[[*batch.COLUMNS]].to_csv(dest/"inputs.csv",index=False)
        for file in (s.LOCK,gate.SPEC,s.SPEC,SCHEMA,s.OUT/"timing.json"):
            shutil.copyfile(file,dest/file.name)
        with gzip.open(dest/"records.json.gz","wt") as f:
            json.dump(evidence,f,allow_nan=False)
        cfd.save(dest/"failed_attempts.json",failed)
        runs = []
        for f in sorted(LOG.glob("*/batch.json")):
            job = gate.load(f)
            if STAGES[job["stage"]]<=len(frame):
                runs.append(job)
                shutil.copyfile(f.with_name("resources.csv"),dest/(f.parent.name+".csv"))
        cfd.save(dest/"batches.json",runs)
        cfd.save(dest/"release.json",dict(version=s.CFG["dataset"],stage=stage,n=len(frame),
                partition="train",created_utc=prod.now(),previous_stage=prior,failed_attempts=len(failed),
                sha256={p.name:cfd.digest(p.read_bytes()) for p in dest.iterdir()}))
        dest.rename(target)
    return read_release(stage)


if __name__=="__main__":
    with cfd.lock(LOG):
        print(publish(sys.argv[1]).shape)
