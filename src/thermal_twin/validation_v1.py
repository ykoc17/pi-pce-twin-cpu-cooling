"""One-way physical validation gate. No training, sample design or model fitting."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd
from thermal_twin import cfd, setpoint as sp, workload as w

SPEC = Path("configs/cfd/validation_v1.json")
OUT = Path("results/validation_v1")
ROOT = Path("runs/cfd/validation_v1")
COVER = Path("results/setpoint/coverage.csv")
CAND = Path("results/calibration/candidate.json")
ID = "observation_id"
IDS = [f"ss_{i:04d}" for i in range(14,18)]
MODES = ("primary","measured_flow")
GROUPS = {"all":[w.CLEAR,"suspected","strong","indeterminate"],"normal":[w.CLEAR],
          "throttling":["suspected","strong"],"indeterminate":["indeterminate"]}
OBS = {"peak":sp.TARGET_COLUMN,"CPU1":"position1_C","CPU2":"position2_C","outlet":"server_outlet_C"}
PRED = {"peak":"T_max_C","CPU1":"CPU1_max_C","CPU2":"CPU2_max_C","outlet":"outlet_C"}


def load(p):
    return json.loads(p.read_text())


def design():
    d = pd.read_csv(COVER).set_index(ID)
    if list(d.index)!=IDS or not d.case_id.eq(4).all():
        raise ValueError("Case assignment changed")
    return d


def snapshot():
    candidate = load(CAND)
    cfg = cfd.configuration("M1","coarse",candidate["physical"])
    model = cfd.identity({},"M1",cfg)
    model.pop("inputs")
    model["mapping_sha256"] = cfd.digest(cfd.MAPPING.read_bytes())
    if model["mapping_sha256"]!=candidate["mapping"] or cfg["fin"]["H_W_m3K"]!=6280:
        raise ValueError("Calibration mismatch")
    files = [Path(__file__),COVER,CAND,sp.SPLIT,w.RULES,Path("configs/data_config.py"),
             *[Path("src/thermal_twin")/(s+".py") for s in
               ("verification","setpoint","airflow","experimental","workload","preprocessing")]]
    return dict(version="M1-validation-v1",model=model,candidate=candidate,mapping=load(cfd.MAPPING),
                hashes={p.name:cfd.digest(p.read_bytes()) for p in files},screen=load(w.RULES),
                case=4,windows=list(design().index),groups=GROUPS,inputs=sp.X,
                assumptions="P/18 per CPU, Q/9, no bypass or auxiliary heat, ideal contact, SST, 160 energy steps",
                observation="max of two solid peaks vs max of 18 sensor window means. Positions vs means of nine.",
                eligibility="All four original windows prescribed power. Normal subset only no apparent throttling.",
                score="Prediction minus measurement. Equal windows. Normalize RMSE by observed range. R2 descriptive only for >=4 variable observations.",
                decision="No deployment. Require four accepted primary solves and increasing peak with load in this case for educational use. Conditional only if extrapolation, systematic misses or insufficient independent cases. No approved engineering tolerance.",
                surrogate="Separate synthetic tests. Provisional 1 K RMSE review scale from numerical budget. No experimental tuning.")


def freeze():
    data = dict(created_utc=datetime.now(timezone.utc).isoformat(),snapshot=snapshot())
    with SPEC.open("x") as f:
        json.dump(data,f,indent=2,allow_nan=False)
    with SPEC.with_suffix(".sha256").open("x") as f:
        f.write(cfd.digest(SPEC.read_bytes())+"\n")


def check():
    if cfd.digest(SPEC.read_bytes())!=SPEC.with_suffix(".sha256").read_text().strip():
        raise ValueError("Freeze digest changed")
    snap = load(SPEC)["snapshot"]
    if snap!=snapshot():
        raise ValueError("Model or protocol drift")
    return snap


def stats(y,p):
    y,p = np.asarray(y,float),np.asarray(p,float)
    if not len(y):
        return dict(n=0)
    if not np.isfinite([y,p]).all():
        raise ValueError("Incomplete scores")
    e = p-y
    rmse = np.sqrt(np.mean(e**2))
    return dict(n=len(y),cases=1,mae=np.mean(abs(e)),rmse=rmse,bias=e.mean(),
                max_abs=max(abs(e)),under=max(0.,-min(e)),span=np.ptp(y),
                nrmse_pct=100*rmse/np.ptp(y) if np.ptp(y)>0 else None,
                r2=1-np.sum(e**2)/np.sum((y-y.mean())**2) if len(y)>=4 and np.ptp(y)>0 else None)


def scores(table):
    rows = []
    for mode in MODES:
        for group,labels in GROUPS.items():
            d = table[(table["mode"]==mode)&table.classification.isin(labels)]
            for k,col in OBS.items():
                rows.append(dict(mode=mode,group=group,target=k,**stats(d[col],d[PRED[k]])))
            if mode=="primary":
                rows.append(dict(mode=mode,group=group,target="flow",**stats(d[sp.FLOW],d.Q_m3_h)))
    return pd.DataFrame(rows)


def run(mode):
    snap = check()
    d = design()
    if mode=="measured_flow":
        q = pd.read_csv(sp.DATA/"held_out.csv",usecols=[ID,sp.FLOW]).set_index(ID)[sp.FLOW]
    elif mode!="primary":
        raise ValueError(mode)
    folder = OUT/mode
    folder.mkdir(exist_ok=True,parents=True)
    def solve(sid):
        p,t,s = d.loc[sid,sp.X]
        kwargs = dict(S_fraction=s) if mode=="primary" else dict(Q_m3_h=q.at[sid])
        rec = cfd.run(P_W=p,T_inlet_C=t,variant="M1",mesh_level="coarse",
                      physical=snap["candidate"]["physical"],root=ROOT/mode,partition="diagnostic",**kwargs)
        print(mode,sid,rec["status"],rec.get("error",""),flush=True)
        path = folder/(sid+".json")
        if rec["status"]!="success" or not all(rec["quality"].values()):
            cfd.save(folder/(sid+"_"+rec["run_id"]+"_failed.json"),rec)
            return False
        if path.exists() and load(path)!=rec:
            raise ValueError("Existing accepted record differs")
        cfd.save(path,rec)
        return True
    with ThreadPoolExecutor(2) as pool:
        ok = list(pool.map(solve,IDS))
    if not all(ok):
        raise RuntimeError("Review failed runs before scoring")


if __name__=="__main__":
    for arg in sys.argv[1:]:
        if arg=="freeze":
            freeze()
        else:
            run(arg)
