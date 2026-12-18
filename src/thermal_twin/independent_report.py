"""Evaluation only. No regression, model ranking or update path."""
from pathlib import Path
import timeit

import numpy as np
import pandas as pd

from thermal_twin import pi_pce as pi, standard_pce as pce
from thermal_twin.independent import DATA, batch, cfd, frozen, gate
from thermal_twin.pce_study import metrics

ROOT = DATA/"releases"/frozen.VERSION
OUT = Path("results/independent")/frozen.VERSION
COLS = list(pce.INPUTS)


def read():
    frozen.verify()
    release = gate.load(ROOT/"release.json")
    if release["freeze"] != frozen.MANIFEST or any(
            frozen.sha(ROOT/name)!=h for name,h in release["sha256"].items()):
        raise ValueError("Unexpected validation release")
    design = pd.DataFrame(batch.read_design(ROOT/"inputs.csv"))
    lock = gate.load(DATA/"releases/A/freeze.json")
    if frozen.sha(ROOT/"inputs.csv")!=lock["hashes"][str(DATA/"test.csv")]:
        raise ValueError("Changed test design")
    frame = pd.read_csv(ROOT/"test.csv")
    pd.testing.assert_frame_equal(frame[list(batch.COLUMNS)],design,rtol=1e-14,atol=1e-14)
    if (len(frame)!=50 or not frame.partition.eq("test").all()
            or not frame.numerically_valid.all() or not frame.physically_admissible.all()
            or not frame.status.eq("success").all() or not np.isfinite(frame.T_max_C).all()):
        raise ValueError("Require complete audited test data")
    return frame, release


def moments(model, y, pred):
    """Empirical central moments with denominator n for both equal-weight designs."""
    rows = []
    for label, fn, reference in [
        ("mean_C",np.mean,model.mean()), ("variance_K2",np.var,model.variance()),
        ("sd_K",np.std,np.sqrt(model.variance()))]:
        actual, fitted = fn(y), fn(pred)
        rows.append(dict(moment=label,CFD_test=actual,surrogate_test=fitted,
                         analytical_reference=reference,paired=fitted-actual,
                         design=reference-fitted,total=reference-actual))
    return rows


def benchmark(model,x,wall,mean_run):
    # Warm model, single-row latency and vectorized batch throughput separately.
    def seconds(inputs):
        model.predict(inputs)
        return float(np.median(timeit.repeat(lambda:model.predict(inputs),number=100,repeat=9)))/100
    single = float(np.median([seconds(row) for row in x[::10]]))
    vector = seconds(x)
    return dict(single_s=single,batch_s=vector,mean_CFD_run_s=mean_run,
                single_speedup=mean_run/single,batch_speedup=wall/vector)


def assess(model,frame,rules):
    x = frame[COLS].to_numpy()
    y = frame.T_max_C.to_numpy()
    pred = model.predict(x)
    u = (pce.standardize(x,model.bounds)+1)/2
    regions = dict(all_points=np.ones(len(x),bool),high_power=u[:,0]>=.8,
                   warm_inlet=u[:,1]>=.8,low_cooling=u[:,2]<.2)
    scores = []
    for region,mask in regions.items():
        worst = frame.sample_id.to_numpy()[mask][np.argmin((pred-y)[mask])]
        scores.append(dict(region=region,n=int(mask.sum()),min_error_id=worst,
                           **metrics(y[mask],pred[mask])))
    grid = pi.grid(model.bounds,rules["grid_side"])
    margin = model.gradient(grid)*pi.SIGNS
    if not np.isfinite(margin).all():
        raise ValueError("Nonfinite derivative")
    signs, locations = [], []
    for j,key in enumerate(COLS):
        vals = margin[:,j]
        idx = np.flatnonzero(vals < -rules["sign_tolerance"])
        signs.append(dict(axis=key,n=len(vals),count=len(idx),fraction=len(idx)/len(vals),
                          worst=max(0.,-vals.min()),min_signed=vals.min(),
                          **dict(zip(COLS,grid[vals.argmin()]))))
        locations.extend(dict(axis=key,magnitude=-vals[i],**dict(zip(COLS,grid[i]))) for i in idx)
    checks = {k:scores[0][k]<=rules["limits"][k] for k in ("rmse_K","mae_K","max_abs_K","under_K")}
    checks["derivatives"] = sum(r["count"] for r in signs)<=rules["allowed_violations"]
    return pred,scores,signs,locations,checks


def main():
    frame, release = read()
    rules = gate.load(frozen.BUNDLE/"criteria.json")
    wall = sum(j["elapsed_s"] for j in release["batches"])
    train = gate.load(frozen.BUNDLE/"prior_review.json")["cost"]
    summary = dict(freeze=frozen.MANIFEST,release_sha256=frozen.sha(ROOT/"release.json"),
                   training_wall_s=train,test_wall_s=wall,total_wall_s=train+wall,
                   boundary=rules["boundary"],models={})
    tables = {name:[] for name in ("scores","moments","signs","locations","runtime")}
    for role, family in frozen.ROLES.items():
        model = frozen.load_frozen(role)
        pred,scores,signs,locations,checks = assess(model,frame,rules)
        frame[family+"_C"] = pred
        frame[family+"_error_K"] = pred-frame.T_max_C
        summary["models"][family] = dict(role=role,checks=checks,passed=all(checks.values()))
        timing = benchmark(model,frame[COLS].to_numpy(),wall,frame.runtime_s.mean())
        for name,rows in zip(tables,(scores,moments(model,frame.T_max_C.to_numpy(),pred),
                                     signs,locations,[timing]),strict=True):
            tables[name].extend(dict(family=family,**r) for r in rows)
    OUT.mkdir(exist_ok=True,parents=True)
    for name,rows in tables.items():
        pd.DataFrame(rows,columns=None if rows else ["family","axis","magnitude",*COLS]).to_csv(
            OUT/(name+".csv"),index=False)
    frame.to_csv(OUT/"predictions.csv",index=False)
    cfd.save(OUT/"summary.json",summary)
    print(summary)


if __name__=="__main__":
    main()
