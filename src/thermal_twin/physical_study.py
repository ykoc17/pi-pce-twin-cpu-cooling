"""One-factor-at-a-time development experiments against the equal-share M1."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import sys

from thermal_twin import cfd, verification as v
from thermal_twin.auxiliary import OUT
from thermal_twin.split_study import WINDOWS

INDIVIDUAL = ("M4b","M6","M4","M5")


def solve(task):
    sid,name = task
    x = v.operating(sid)
    x.pop("Q_m3_h")
    rec = cfd.run(**x,variant=name,partition="development",mesh_level="coarse")
    print(sid,name,rec["status"],rec.get("error",rec.get("outputs",{}).get("T_max_C")),flush=True)
    if rec["status"]!="success":
        raise RuntimeError((name,sid,rec["run_id"],rec.get("error")))
    folder = cfd.ROOT/"development"/rec["config_hash"]/rec["run_id"]
    result = dict(window=sid,run=rec,summary=v.load(folder/"summary.json"))
    cfd.save(OUT/f"{sid}_{name}.json",result)


def run(combined=False):
    v.check_freeze()
    OUT.mkdir(exist_ok=True,parents=True)
    if combined:
        for sid,name in product(WINDOWS,INDIVIDUAL):
            r = v.load(OUT/f"{sid}_{name}.json")["run"]
            if r["status"]!="success" or r["job"]["configuration"]!=cfd.configuration(name):
                raise ValueError("Check individual runs first")
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(solve,product(WINDOWS,("M7",) if combined else INDIVIDUAL)))


if __name__=="__main__":
    run("--combined" in sys.argv)
