"""Training-only Stage A review. No batch submission, model freeze or test reader."""
import json
from pathlib import Path
from time import perf_counter
import numpy as np
import pandas as pd
from thermal_twin import pce_study as base, pi_study, pi_pce as pi, standard_pce as pce
from thermal_twin.cfd import digest, save

RULES = Path("configs/experiments/sequential_review.json")
OUT = Path("results/sequential_review/A")


def read(path):
    return json.loads(path.read_text())


def failures(row,rules):
    fail = [k for k,v in rules["limits"].items() if not row[k]<=v]
    if not row["min_ratio"]>=rules["min_ratio"]:
        fail.append("ratio")
    if row["min_rank"]!=row["n_basis"]:
        fail.append("rank")
    if row["violations"]!=rules["allowed_violations"]:
        fail.append("signs")
    return fail


def gain(a,b,rules):
    if not a.index.equals(b.index):
        raise ValueError("Unpaired repeats")
    delta = a-b
    mean,sd = float(delta.mean()),float(delta.std())
    return dict(mean_gain_K=mean,paired_sd_K=sd,
                meaningful=mean>=rules["minimum_paired_gain_K"] and mean>sd)


def replay(data,bounds,plan,cfg,rules,settings):
    grid = pi.grid(bounds,rules["grid_side"])
    timings,signs,violations = [],[],[]
    for family in rules["families"]:
        folder = Path("results")/family/"A"
        solver = pi.ConstrainedSolver(bounds,**{k:v for k,v in settings.items() if k!="selection"})
        def timed(a,y,p,r):
            t = perf_counter()
            c,info = (pce.solve if family=="standard_pce" else solver)(a,y,p,r)
            timings.append(dict(family=family,degree=p,n_fit=len(y),elapsed_s=perf_counter()-t))
            return c,info
        t = perf_counter()
        models,_,fits,pred,_ = base.evaluate(data,bounds,plan,cfg,solver=timed)
        duration = perf_counter()-t
        pd.testing.assert_frame_equal(pred,pd.read_csv(folder/"oof.csv"),rtol=1e-10,atol=1e-10)
        pd.testing.assert_frame_equal(fits[["rank","ratio","condition"]],pd.read_csv(folder/"fits.csv")[["rank","ratio","condition"]])
        stored = pce.StandardPCE.load(folder/"provisional.json")
        np.testing.assert_array_equal(stored.coefficients,models[stored.degree].coefficients)
        for p,m in models.items():
            for j,name in enumerate(pce.INPUTS):
                margin = m.gradient(grid)[:,j]*pi.SIGNS[j]
                idx = np.flatnonzero(margin < -rules["sign_tolerance"])
                signs.append(dict(family=family,degree=p,axis=name,count=len(idx),fraction=len(idx)/len(grid),
                                  worst=max(0.,-float(margin.min())),min_signed=float(margin.min())))
                for i in idx:
                    violations.append(dict(family=family,degree=p,axis=name,**dict(zip(pce.INPUTS,grid[i])),
                                           magnitude=-margin[i]))
        t_frame = pd.DataFrame([t for t in timings if t["family"]==family])
        t_frame["evaluation_wall_s"] = duration
        t_frame.to_csv(OUT/(family+"_timing.csv"),index=False)
    pd.DataFrame(signs).to_csv(OUT/"signs.csv",index=False)
    pd.DataFrame(violations).to_csv(OUT/"locations.csv",index=False)


def assess():
    rules = read(RULES)
    cfg,settings = read(base.SPEC),read(pi_study.SPEC)
    data,bounds = base.load_stage("A")
    plan = read(base.SPLITS/"A.json")
    if (cfg["min_ratio"]!=rules["min_ratio"] or settings["tol"]!=rules["sign_tolerance"]
        or settings["diagnostic_side"]!=rules["grid_side"] or cfg["folds"]!=5 or cfg["repeats"]!=20
        or plan["train_sha256"]!=digest((base.ROOT/"A/train.csv").read_bytes())
        or base.make_splits(data.sample_id.tolist(),cfg)!=plan["splits"]):
        raise ValueError("Training protocol changed")
    OUT.mkdir(exist_ok=True,parents=True)
    replay(data,bounds,plan,cfg,rules,settings)
    joint = pd.read_csv(pi_study.OUT/"A/fits.csv")
    if not joint.converged.all():
        raise ValueError("Unresolved QP failures")
    summary,regions,curves,improvements = [],[],[],[]
    for family,tag in [("standard_pce","ols"),("pi_pce","pi")]:
        folder = Path("results")/family/"A"
        oof = pd.read_csv(folder/"oof.csv")
        reps = pd.read_csv(folder/"repeats.csv")
        fits = pd.read_csv(folder/"fits.csv")
        for (n,p),g in oof.groupby(["n_fit","degree"]):
            sub = fits[(fits.n_fit==n)&(fits.degree==p)]
            vals = reps[(reps.n_fit==n)&(reps.degree==p)]
            if len(vals)!=20 or len(g)!=1000 or not g.groupby(["sample_id","repeat"]).size().eq(1).all():
                raise ValueError("Incomplete pairing")
            audit = joint[(joint.degree==p)&(joint.n_fit==n)]
            if n==40:
                sub = pd.concat([sub,fits[(fits.degree==p)&(fits.kind=="full")]])
                audit = pd.concat([audit,joint[(joint.degree==p)&(joint.kind=="full")]])
            counts = audit[[tag+"_"+k+"_violations" for k in "PTS"]].sum(axis=1)
            row = dict(family=family,n_fit=n,degree=p,n_basis=pce.terms(int(p)),
                       min_rank=sub["rank"].min(),min_ratio=sub.ratio.min(),max_condition=sub.condition.max(),
                       violations=int(counts.sum()),violating_fits=int((counts>0).sum()),
                       repeat_sd_K=vals.rmse_K.std(),**base.metrics(g.observed_C,g.predicted_C))
            curves.append(row)
            if n!=40:
                continue
            summary.append(dict(**row,failed=",".join(failures(row,rules)) or "none"))
            d = g.merge(data[["sample_id",*pce.INPUTS]],on="sample_id",validate="many_to_one")
            u = (d[list(pce.INPUTS)].values-bounds[:,0])/np.ptp(bounds,axis=1)
            for name,mask in zip(["high_power","warm_inlet","low_cooling"],[u[:,0]>=.8,u[:,1]>=.8,u[:,2]<.2]):
                a = d[mask]
                regions.append(dict(family=family,degree=p,region=name,points=a.sample_id.nunique(),
                                    **base.metrics(a.observed_C,a.predicted_C)))
        own = pd.DataFrame([r for r in curves if r["family"]==family])
        best = own.sort_values(["rmse_K","degree"]).drop_duplicates("n_fit")
        for label,group in [*own.groupby("degree"),("best",best)]:
            last = None
            for r in group.sort_values("n_fit").itertuples():
                v = reps[(reps.n_fit==r.n_fit)&(reps.degree==r.degree)].set_index("repeat").rmse_K.sort_index()
                if last is not None:
                    improvements.append(dict(family=family,curve=label,start=last,end=r.n_fit,
                                             **gain(prev,v,rules)))
                last,prev = r.n_fit,v
    table = pd.DataFrame(summary)
    curves = pd.DataFrame(curves)
    best = curves.sort_values(["rmse_K","degree"]).drop_duplicates(["family","n_fit"])
    for name,d in [("candidates",table),("regions",regions),("learning",curves),("best",best),
                   ("improvements",improvements)]:
        pd.DataFrame(d).to_csv(OUT/(name+".csv"),index=False)
    passing = table[table.failed=="none"].sort_values(["rmse_K","degree"]).drop_duplicates("family")
    choices = {r.family:int(r.degree) for r in passing.itertuples()}
    decision = dict(stage="A",recommendation="STOP" if set(choices)==set(rules["families"]) else "EXTEND",
                    passing_degrees=choices,first_pass={k:"A" if k in choices else None for k in rules["families"]},
                    criteria_sha256=digest(RULES.read_bytes()),training_sha256=plan["train_sha256"],
                    splits_sha256=digest((base.SPLITS/"A.json").read_bytes()),thermal_boundary=rules["boundary"],
                    cost=read(Path("results/production_v1/A/summary.json"))["total_wall_s"],
                    status="awaiting manual decision")
    save(OUT/"recommendation.json",decision)
    print(table.to_string(index=False))


if __name__=="__main__":
    assess()
