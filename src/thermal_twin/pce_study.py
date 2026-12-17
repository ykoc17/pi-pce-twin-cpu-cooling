"""Training-only, repeated paired comparisons for the synthetic M1 releases."""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from thermal_twin import standard_pce as pce
from thermal_twin.cfd import digest, save
from thermal_twin.production_release import ROOT, STAGES, read_release

SPEC = Path("configs/experiments/standard_pce.json")
OUT = Path("results/standard_pce")
SPLITS = Path("results/pce_splits")


def load_stage(stage):
    if stage not in STAGES:
        raise ValueError("Expected a published training stage")
    data = read_release(stage)
    if (len(data)!=STAGES[stage] or not data.partition.eq("train").all()
        or not data.status.eq("success").all() or not data.numerically_valid.all()
        or not data.physically_admissible.all() or data.sample_id.duplicated().any()
        or not np.array_equal(data.sequence_index,np.arange(1,len(data)+1))):
        raise ValueError("Invalid training release")
    ref = json.loads((ROOT/stage/"freeze.json").read_text())
    bounds = pce.domain(ref["bounds"])
    pce.standardize(data[list(pce.INPUTS)],bounds)
    return data,bounds


def make_splits(ids,cfg):
    """The order of each fitting pool defines all nested learning subsets."""
    k = cfg["folds"]
    if not 2<=k<=len(ids) or len(ids)%k or cfg["repeats"]<2 or len(set(ids))!=len(ids):
        raise ValueError("Invalid split configuration")
    rng = np.random.default_rng(cfg["seed"])
    plan = []
    for repeat in range(1,cfg["repeats"]+1):
        folds = np.array_split(rng.permutation(ids),k)
        for fold,valid in enumerate(folds,1):
            pool = np.concatenate([a for i,a in enumerate(folds,1) if i!=fold])
            plan.append(dict(repeat=repeat,fold=fold,validation=valid.tolist(),
                             fit_order=rng.permutation(pool).tolist()))
    return plan


def split_file(stage,data,cfg):
    SPLITS.mkdir(parents=True,exist_ok=True)
    file = SPLITS/(stage+".json")
    plan = dict(stage=stage,train_sha256=digest((ROOT/stage/"train.csv").read_bytes()),
                seed=cfg["seed"],folds=cfg["folds"],repeats=cfg["repeats"],
                splits=make_splits(data.sample_id.tolist(),cfg))
    if file.exists():
        if json.loads(file.read_text())!=plan:
            raise ValueError("Existing shared split plan differs. Version the new comparison separately.")
    else:
        save(file,plan)
    return file,plan


def metrics(y,p):
    y,p = np.asarray(y,float),np.asarray(p,float)
    e = p-y
    spread = np.sum((y-y.mean())**2)
    rmse = float(np.sqrt(np.mean(e**2)))
    return dict(r2=float(1-e@e/spread) if spread else None,mae_K=float(np.mean(abs(e))),
                rmse_K=rmse,nrmse_pct=float(100*rmse/np.ptp(y)) if np.ptp(y) else None,
                bias_K=float(e.mean()),max_abs_K=float(abs(e).max()),under_K=float(max(0.,-e.min())))


def evaluate(data,bounds,plan,cfg,*,solver=pce.solve):
    x = data[list(pce.INPUTS)].to_numpy()
    y = data[pce.TARGET].to_numpy()
    ids = data.sample_id.to_numpy()
    loc = dict(zip(ids,range(len(ids))))
    ratios,records,predictions,training,models = [],[],[],[],{}
    degrees = range(1,cfg["max_degree"]+1)
    if not degrees:
        raise ValueError("Expected a positive degree cap")
    designs = {p:pce.basis(x,bounds,p) for p in degrees if pce.admissible(len(y),p,cfg["min_ratio"])}

    def regress(kind,fit,valid,repeat,fold):
        for p in degrees:
            eligible = pce.admissible(len(fit),p,cfg["min_ratio"])
            key = dict(kind=kind,repeat=repeat,fold=fold,n_fit=len(fit),degree=p,
                       n_basis=pce.terms(p),ratio=len(fit)/pce.terms(p))
            ratios.append(dict(**key,eligible=eligible))
            if not eligible:
                continue
            a = designs[p]
            c,info = solver(a[fit],y[fit],p,cfg["min_ratio"])
            train = a[fit]@c
            rec = dict(key,**info,**{"train_"+k:v for k,v in metrics(y[fit],train).items()})
            if kind=="full":
                models[p] = pce.StandardPCE(bounds,p,c)
                for i in fit:
                    training.append(dict(degree=p,sample_id=ids[i],observed_C=y[i],predicted_C=train[i],
                                         error_K=train[i]-y[i]))
            else:
                predicted = a[valid]@c
                rec.update(metrics(y[valid],predicted))
                for i,value in zip(valid,predicted):
                    predictions.append(dict(**key,sample_id=ids[i],observed_C=y[i],
                                            predicted_C=value,error_K=value-y[i]))
            records.append(rec)

    regress("full",np.arange(len(y)),None,0,0)
    for split in plan["splits"]:
        pool = np.array([loc[k] for k in split["fit_order"]])
        valid = np.array([loc[k] for k in split["validation"]])
        for n in sorted(set(cfg["learning_sizes"])):
            if n<=0:
                raise ValueError("Invalid learning size")
            if n<len(pool):
                regress("subset",pool[:n],valid,split["repeat"],split["fold"])
        regress("cv",pool,valid,split["repeat"],split["fold"])
        # Split the outer validation block into two. Add the opposite half
        # to the training pool and score only the five still-unseen rows.
        if len(valid)%2==0:
            halves = np.split(valid,2)
            for i,held in enumerate(halves):
                regress("half_fold",np.r_[pool,halves[1-i]],held,split["repeat"],2*split["fold"]-1+i)
    return models,*(pd.DataFrame(r) for r in (ratios,records,predictions,training))


def summarize(records,pred,plan):
    rows,reps = [],[]
    for (kind,degree,n),g in pred.groupby(["kind","degree","n_fit"]):
        if g.groupby(["repeat","fold"]).ngroups!=len(plan["splits"])*(2 if kind=="half_fold" else 1):
            continue
        key = dict(kind=kind,degree=int(degree),n_fit=int(n))
        r = records[(records.kind==kind)&(records.degree==degree)&(records.n_fit==n)]
        scores = []
        for rep,d in g.groupby("repeat"):
            m = metrics(d.observed_C,d.predicted_C)
            reps.append(dict(**key,repeat=int(rep),**m))
            scores.append(m["rmse_K"])
        rows.append(dict(**key,n_basis=int(r.n_basis.iloc[0]),ratio=float(r.ratio.min()),
                         **metrics(g.observed_C,g.predicted_C),
                         repeat_sd_K=np.std(scores,ddof=1),repeat_min_K=min(scores),repeat_max_K=max(scores),
                         fold_sd_K=r.rmse_K.std(),fold_min_K=r.rmse_K.min(),fold_max_K=r.rmse_K.max(),
                         median_condition=r.condition.median(),max_condition=r.condition.max(),
                         min_rank=int(r["rank"].min()),mean_fit_rmse_K=r.train_rmse_K.mean()))
    return pd.DataFrame(rows),pd.DataFrame(reps)


def study(stage):
    cfg = json.loads(SPEC.read_text())
    data,bounds = load_stage(stage)
    file,plan = split_file(stage,data,cfg)
    models,ratios,records,pred,training = evaluate(data,bounds,plan,cfg)
    if pred.empty:
        raise ValueError("No admissible validation fits")
    scores,reps = summarize(records,pred,plan)
    cv = scores[scores.kind=="cv"].sort_values(["rmse_K","degree"])
    if cv.empty:
        raise ValueError("No comparable degree across all folds")
    selected = int(cv.iloc[0].degree)
    model = models[selected]
    dest = OUT/stage
    dest.mkdir(parents=True,exist_ok=True)
    full = records[records.kind=="full"].dropna(axis=1,how="all")
    for name,d in [("eligibility",ratios),("fits",records),("oof",pred),("training",training),
                   ("scores",scores),("repeats",reps),("full",full)]:
        d.to_csv(dest/(name+".csv"),index=False)
    metadata = dict(stage=stage,train_sha256=plan["train_sha256"],split_file=str(file),
                    split_sha256=digest(file.read_bytes()),configuration=cfg,solver="numpy.linalg.lstsq",
                    numpy=np.__version__,regularization=None,cv=cv.iloc[0].to_dict(),
                    diagnostics=full[full.degree==selected].iloc[0].to_dict(),
                    model_sha256=data.model_sha256.unique().tolist())
    model.save(dest/"provisional.json",metadata)
    coeffs = [dict(degree=p,P=int(i),T=int(j),S=int(k),coefficient_C=v)
              for p,m in models.items() for (i,j,k),v in zip(pce.indices(p),m.coefficients)]
    pd.DataFrame(coeffs).to_csv(dest/"coefficients.csv",index=False)
    print(scores.round(5).to_string(index=False))
    return model,dest


if __name__=="__main__":
    study(sys.argv[1])
