"""Matched development diagnostics, separate from held-out validation."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

from thermal_twin import cfd, verification as v
from thermal_twin.power_split import observations, OUT

WINDOWS = ("ss_0008","ss_0012","ss_0006")
MODELS = ("M1","M2","M3","measured_split")
PAIRS = [(sid,"coarse") for sid in WINDOWS]+[("ss_0012","medium")]


def solve(task):
    (sid,level),name = task
    x = v.operating(sid)
    archive = Path("results/M1")/f"{sid}_{level}.json"
    if name=="M1" and sid in v.WINDOWS:
        evidence = v.load(archive)
        rec = evidence["run"]
        if rec["job"]["inputs"]!=x or rec["job"]["configuration"]!=cfd.configuration(name,level):
            raise ValueError("Archived M1 settings changed")
    else:
        physical = {}
        if name=="measured_split":
            physical["measured_alpha"] = float(observations()[0].at[sid,"alpha"])
        x.pop("Q_m3_h")
        rec = cfd.run(**x,variant=name,partition="development",mesh_level=level,physical=physical)
        if rec["status"]!="success":
            raise RuntimeError((sid,name,rec.get("error"),rec["run_id"]))
        folder = cfd.ROOT/"development"/rec["config_hash"]/rec["run_id"]
        evidence = dict(window=sid,run=rec,summary=v.load(folder/"summary.json"))
    if rec["outputs"]["prescribed_power_scenario"]!=("equal_fixed" if name=="M1" else name):
        raise ValueError("Invalid split label")
    dest = OUT/"runs"
    dest.mkdir(exist_ok=True,parents=True)
    cfd.save(dest/f"{sid}_{level}_{name}.json",evidence)
    print(sid,level,name,rec["outputs"]["T_max_C"],flush=True)


if __name__=="__main__":
    v.check_freeze()
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(solve,product(PAIRS,MODELS)))
