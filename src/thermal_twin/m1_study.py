"""Small paired M1 comparison. No fitting or production design."""
from pathlib import Path
import sys

from thermal_twin import cfd, verification as v

OUT = Path("results/M1")
VARIATIONS = {"low_H":{"H_W_m3K":7500},"high_H":{"H_W_m3K":22500},
              "higher_D":{"D_m2_inv":1500000},"higher_F":{"F_m_inv":10}}


def cases():
    for level in ("coarse","medium"):
        for sid in reversed(v.WINDOWS):
            yield sid+"_"+level,sid,level,{}
    for name,changes in VARIATIONS.items():
        yield name,"ss_0012","coarse",changes


def study(selected):
    v.check_freeze()
    unknown = set(selected)-{task[0] for task in cases()}
    if unknown:
        raise ValueError(f"Unknown M1 runs {unknown}")
    OUT.mkdir(exist_ok=True,parents=True)
    for name,sid,level,changes in cases():
        if selected and name not in selected:
            continue
        x = v.operating(sid)
        x.pop("Q_m3_h")
        rec = cfd.run(**x,variant="M1",partition="development",mesh_level=level,physical={"fin":changes})
        print(name,rec["status"],rec.get("error",rec["outputs"]["T_max_C"] if "outputs" in rec else ""),flush=True)
        if rec["status"]!="success":
            raise RuntimeError(rec)
        folder = cfd.ROOT/"development"/rec["config_hash"]/rec["run_id"]
        cfd.save(OUT/(name+".json"),dict(window=sid,run=rec,summary=v.load(folder/"summary.json")))


if __name__=="__main__":
    study(sys.argv[1:])
