"""Append a single approved training increment using the frozen v1 run cache."""
from datetime import datetime, timezone
from pathlib import Path
import shutil
import sys
import threading
import time
import uuid
import pandas as pd
from thermal_twin import cfd, sampling_report as report, sampling_v1 as s
from thermal_twin.sampling_v1 import gate, batch, CFG, STAGES, DATA

ROOT = DATA/"releases"
BASE = report.BASE
LOG = BASE/"execution"


def now():
    return datetime.now(timezone.utc).isoformat()


def plan(stage,design,manifest,accepted):
    """Only submit missing or previously unsuccessful rows in the next prefix."""
    n = STAGES[stage]
    start = [0,*STAGES.values()][list(STAGES).index(stage)]
    previous = {r["sample_id"] for r in design[:start]}
    if not previous<=accepted:
        raise ValueError("Earlier stage incomplete")
    todo = []
    for row in design[:n]:
        sid = row["sample_id"]
        old = manifest.get(sid,{})
        if old.get("status")=="success":
            if old["sample"]!=row or sid not in accepted:
                raise ValueError(f"Unverified success {sid}")
        else:
            todo.append(sid)
    return todo


def verify_existing(stage,design,snap):
    manifest = batch.load(BASE/"train/manifest.json")
    registry = gate.load(BASE/"design.json")
    if registry["signature"]!=snap["model"]:
        raise ValueError("Frozen environment differs")
    for i,row in enumerate(design,1):
        if registry["points"][row["sample_id"]]!=dict(row,position=i,partition="train"):
            raise ValueError("Registered design changed")
    frame = report.support(pd.DataFrame(design)).iloc[:STAGES[stage]]
    accepted = set()
    pilots = pd.read_csv(s.OUT/"pilot.csv").set_index("sample_id")
    for row in frame.to_dict("records"):
        sid = row["sample_id"]
        rec = manifest.get(sid,{})
        if rec.get("status")=="success":
            out = report.extract(row,rec,snap)
            if row["pilot"] and out["run_id"]!=pilots.at[sid,"run_id"]:
                raise ValueError("Pilot provenance changed")
            accepted.add(sid)
    return manifest,accepted


def monitor(folder,stop):
    with (folder/"resources.csv").open("x",buffering=1) as stream:
        print("utc,available_MiB,free_disk_GiB,load_1min,completed,failed",file=stream)
        while True:
            mem = next(int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemAvailable:"))
            load = Path("/proc/loadavg").read_text().split()[0]
            m = batch.load(BASE/"train/manifest.json")
            counts = [sum(r["status"]==k for r in m.values()) for k in ("success","failed")]
            print(now(),mem//1024,round(shutil.disk_usage(".").free/2**30,3),load,*counts,sep=",",file=stream)
            if stop.wait(15):
                break


def extend(stage):
    s.verified()
    snap = gate.check()
    design = batch.read_design(DATA/"train.csv")
    opts = dict(variant="M1",mesh_level="coarse",physical=snap["candidate"]["physical"])
    if cfd.configuration(**opts)!=snap["model"]["configuration"]:
        raise ValueError("Frozen M1 settings changed")
    with cfd.lock(LOG):
        idx = list(STAGES).index(stage)
        if idx and not (ROOT/list(STAGES)[idx-1]/"release.json").is_file():
            raise ValueError("Publish the preceding stage before extending")
        manifest,accepted = verify_existing(stage,design,snap)
        todo = plan(stage,design,manifest,accepted)
        print(f"{stage}: {len(accepted)} verified, {len(todo)} requested",flush=True)
        if not todo:
            return
        if (ROOT/stage).exists():
            raise ValueError("Published stage cannot be changed")
        folder = LOG/(stage+"-"+uuid.uuid4().hex)
        folder.mkdir()
        workers = batch.parallelism(CFG["workers"],"coarse")
        meta = dict(stage=stage,requested=todo,reused=sorted(accepted),started=now(),
                    workers=workers,status="running")
        cfd.save(folder/"batch.json",meta)
        stop = threading.Event()
        observer = threading.Thread(target=monitor,args=(folder,stop),daemon=True)
        observer.start()
        start = time.monotonic()
        try:
            records = batch.batch(design,dataset=CFG["dataset"],partition="train",stage=STAGES[stage],
                                  options=opts,workers=workers,ids=todo)
            meta["failures"] = {k:v.get("error") for k,v in records.items() if v["status"]!="success"}
            if meta["failures"]:
                raise RuntimeError(f"Review failures {meta['failures']} before resuming")
            meta["status"] = "success"
        except BaseException as e:
            meta.update(status="failed",error=repr(e))
            raise
        finally:
            meta.update(elapsed_s=time.monotonic()-start,finished=now())
            stop.set()
            observer.join()
            cfd.save(folder/"batch.json",meta)
            print(meta["status"],meta["elapsed_s"],flush=True)


if __name__=="__main__":
    extend(sys.argv[1])
