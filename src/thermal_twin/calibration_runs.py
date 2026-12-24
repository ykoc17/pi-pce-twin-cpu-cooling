"""Direct M1 calibration experiments on development observations only."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import time

from thermal_twin import cfd, power_split as ps, verification as v

OUT = Path("results/calibration")
GRID = OUT/"runs"


def windows():
    frame,_ = ps.observations()
    return frame.loc[frame.classification=="no apparent"].copy()


def experiment(task):
    sid,level,h = task
    out = GRID/f"{sid}_{level}_{h}.json"
    x = v.operating(sid)
    physical = {"fin":{"H_W_m3K":h}}
    cfg = cfd.configuration("M1",level,physical)
    if out.exists():
        rec = v.load(out)["run"]
        if rec["status"]=="success" and rec["job"]["inputs"]==x and rec["job"]["configuration"]==cfg:
            return
        raise ValueError(f"Stale study record {out}")
    archive = Path("results/power_split/runs")/f"{sid}_{level}_M1.json"
    if h==15000 and archive.exists():
        bundle = v.load(archive)
        rec = bundle["run"]
        if rec["job"]["configuration"]!=cfg or rec["job"]["inputs"]!=x:
            raise ValueError("Archived M1 mismatch")
    else:
        x.pop("Q_m3_h")
        rec = cfd.run(**x,variant="M1",mesh_level=level,physical=physical,partition="development")
        folder = cfd.ROOT/"development"/rec["config_hash"]/rec["run_id"]
        bundle = dict(window=sid,run=rec)
        if (folder/"summary.json").exists():
            bundle["summary"] = v.load(folder/"summary.json")
    print(sid,level,h,rec["status"],rec.get("error",rec.get("outputs",{}).get("T_max_C")),flush=True)
    if rec["status"]!="success" or not all(rec["quality"].values()):
        cfd.save(GRID/(rec["run_id"]+"_failed.json"),bundle)
        return
    cfd.save(out,bundle)


def run(tasks):
    v.check_freeze()
    GRID.mkdir(exist_ok=True,parents=True)
    start = time.monotonic()
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(experiment,tasks))
    print("Elapsed seconds",time.monotonic()-start,flush=True)


if __name__=="__main__":
    ids = list(windows().index)
    if len(sys.argv)>1:
        h = int(sys.argv[1])
        tasks = [(s,"coarse",h) for s in ids]+[(s,"medium",h) for s in v.WINDOWS]
    else:
        tasks = [(s,"coarse",h) for s in ids for h in reversed(v.load(Path("configs/cfd/calibration.json"))["nodes"])]
    run(tasks)
