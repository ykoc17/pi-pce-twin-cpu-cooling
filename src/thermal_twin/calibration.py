"""One-parameter deterministic calibration of M1. No reserved data or raw files."""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import least_squares

from thermal_twin import airflow, setpoint, cfd, m0_report, power_split as ps, verification as v
from thermal_twin.calibration_runs import OUT, GRID, windows

SPEC = Path("configs/cfd/calibration.json")
CFG = v.load(SPEC)
INITIAL = CFG["initial"]
NODES = CFG["nodes"]
BOUNDS = CFG["bounds"]
QCOL = "Q_m3_h"
CPU = ["CPU1_max_C","CPU2_max_C"]
TARGET = ["cpu1_temp_C","cpu2_temp_C"]
PAIRED = Path("results/setpoint/paired.csv")


def read_run(sid,h,level="coarse"):
    path = GRID/f"{sid}_{level}_{h}.json"
    if not path.exists() and level=="medium" and h==INITIAL:
        path = Path("results/M1")/f"{sid}_medium.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing accepted run {path}. Inspect *_failed.json before resuming.")
    b = v.load(path)
    rec,m = b["run"],b["summary"]
    cfg = cfd.configuration("M1",level,physical={"fin":{"H_W_m3K":h}})
    if (rec["job"]["configuration"]!=cfg or rec["job"]["variant"]!="M1" or
        rec["status"]!="success" or rec["partition"]!="development" or not all(rec["quality"].values())
        or rec["job"]["inputs"]!=v.operating(sid)):
        raise ValueError(f"Inconsistent run {path}")
    m0_report.check_balance(m)
    return dict(window=sid,level=level,H=h,run_id=rec["run_id"],config_hash=rec["config_hash"],
                **m["temperatures"],**m["results"],flow_s=m["flow_s"],energy_s=m["energy_s"],
                attempt_s=rec["runtime_s"],residual=m["last100_residual"],
                region_error_W=max(map(abs,m["regional_imbalance_W"].values())))


def temperatures(ids,h,level="coarse"):
    return pd.DataFrame([read_run(s,h,level) for s in ids])[CPU].to_numpy()


def weights(data):
    counts = data.groupby("case_id").case_id.transform("size")
    return np.sqrt(1/(2*counts.to_numpy()*data.case_id.nunique()))[:,None]


def interpolate(h,nodes,responses):
    """Lagrange interpolation in inverse conductance. First axis indexes H."""
    x = 1/np.asarray(nodes,dtype=float)
    if not min(nodes)<=h<=max(nodes):
        raise ValueError("No extrapolation in H")
    result = np.zeros_like(responses[0],dtype=float)
    for i,xi in enumerate(x):
        others = np.delete(x,i)
        result += responses[i]*np.prod((1/h-others)/(xi-others))
    return result


def estimate(data,nodes,values,label):
    target = data[TARGET].to_numpy()
    w = weights(data)
    history = []
    def residual(x):
        h = float(x[0])
        errors = (interpolate(h,nodes,values)-target)*w
        history.append(dict(study=label,call=len(history)+1,H=h,J=float(np.sum(errors**2))))
        return errors.ravel()
    result = least_squares(residual,[float(INITIAL)],bounds=BOUNDS,method="trf",x_scale=INITIAL,
                           ftol=1e-12,gtol=1e-10,xtol=1e-12,max_nfev=100)
    if not result.success:
        raise RuntimeError(result.message)
    h = float(result.x[0])
    step = CFG["resolution_W_m3K"]
    chosen = int(round(h/step)*step)
    return dict(study=label,H=h,rounded=chosen,initial_J=history[0]["J"],fitted_J=float(2*result.cost),
                optimality=float(result.optimality),active_bound=int(result.active_mask[0]),
                sensitivity_norm=float(np.linalg.norm(result.jac)),message=result.message,nfev=result.nfev),history


def dataset():
    d = windows()
    d[QCOL] = setpoint.airflow_m3_h(d[ps.S])
    return d


def fit():
    d = dataset()
    values = np.stack([temperatures(d.index,h) for h in NODES])
    if not np.all(np.diff(values,axis=0)<0):
        raise ValueError("Inspect non-monotone H response")
    result,history = estimate(d,NODES,values,"all_screen_negative")
    cfd.save(OUT/"optimizer.json",result)
    pd.DataFrame(history).to_csv(OUT/"history.csv",index=False)
    print(result,flush=True)
    return result["rounded"]


def refit_air(case,d):
    paired = pd.read_csv(PAIRED,usecols=["case_id",ps.S,setpoint.FLOW])
    if set(paired.case_id)!=set(d.case_id):
        raise ValueError("Unexpected airflow release")
    train = paired[paired.case_id!=case]
    model,*_ = airflow.compare(train,predictor=ps.S)
    name = model["selected"]
    coeff = model["models"][name]["coefficients"]
    q = airflow.evaluate(name,coeff,d[ps.S].to_numpy())
    return q,dict(cases=sorted(map(int,train.case_id.unique())),model=name,coefficients=coeff,
                  range_S=[float(train[ps.S].min()),float(train[ps.S].max())],
                  train_sha256=cfd.digest(train.to_csv(index=False).encode()))


def change_flow(d,values,q):
    # Frozen-property thermal resistance varies smoothly with inverse flow.
    # This numerical interpolation uses no experimental temperature information.
    from scipy.interpolate import interp1d
    u = 1/d[QCOL].to_numpy()
    tin = d[ps.T].to_numpy()[:,None]
    power = d[ps.P].to_numpy()[:,None]/18
    table = (values-tin)/power
    model = interp1d(u,table,axis=1,fill_value="extrapolate")
    return tin+power*model(1/q)


def grouped(d,values):
    rows,history,fits = [],[],{}
    for case in sorted(d.case_id.unique()):
        test = (d.case_id==case).to_numpy()
        train = d.loc[~test]
        q,air = refit_air(case,d)
        adjusted = change_flow(d,values,q)
        fit,steps = estimate(train,NODES,adjusted[:,~test],f"omit_{case}")
        history.extend(steps)
        fits[str(case)] = dict(airflow=air,train_windows=train.index.tolist(),**fit)
        pred = interpolate(fit["H"],NODES,adjusted)
        for i in np.flatnonzero(test):
            s = d[ps.S].iloc[i]
            rows.append(dict(window=d.index[i],case_id=int(case),H=fit["H"],S=s,Q_fold=q[i],
                outside_S=not air["range_S"][0]<=s<=air["range_S"][1],
                outside_CFD_Q=not d[QCOL].min()<=q[i]<=d[QCOL].max(),
                **errors(d.iloc[i],pred[i],"post"),**errors(d.iloc[i],adjusted[-1,i],"pre")))
    cfd.save(OUT/"grouped_fits.json",fits)
    pd.DataFrame(history).to_csv(OUT/"grouped_history.csv",index=False)
    return pd.DataFrame(rows)


def errors(obs,y,prefix):
    vals = {"CPU1":y[0]-obs[TARGET[0]],"CPU2":y[1]-obs[TARGET[1]],
            "rack":max(y)-obs[ps.setpoint.TARGET_COLUMN],"gap":y[1]-y[0]-obs.gap_C}
    return {f"{prefix}_{name}_error_K":diff for name,diff in vals.items()}


if __name__=="__main__":
    fit()
