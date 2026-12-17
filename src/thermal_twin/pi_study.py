"""Paired PI-PCE study on a released synthetic training prefix only."""
import json
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import scipy

from thermal_twin import pi_pce as pi, pce_study as base, standard_pce as pce
from thermal_twin.cfd import digest, save

OUT = Path("results/pi_pce")
SPEC = Path("configs/experiments/pi_pce.json")


def compatibility(data):
    x = data[list(pce.INPUTS)].to_numpy()*pi.SIGNS
    y = data[pce.TARGET].to_numpy()
    delta = x[:,None]-x[None,:]
    comparable = (delta>=0).all(axis=2)&(delta>0).any(axis=2)
    diff = (y[:,None]-y[None,:])[comparable]
    old = pd.read_csv("results/verification/perturbations.csv")
    slope = old.slope*old.variable.map(dict(zip(pce.INPUTS,pi.SIGNS)))
    r = ((data.T_max_C-data.T_inlet_C)/data.CPU1_W).loc[data.S_fraction.sort_values().index]
    result = dict(total_pairs=len(y)*(len(y)-1)//2,comparable=len(diff),
                  wrong_order=int((diff < -1e-8).sum()),smallest_rise_K=float(diff.min()) if len(diff) else None,
                  isolated_pairs=int(((delta[comparable]>0).sum(axis=1)==1).sum()),
                  increasing_resistance_steps=int((np.diff(r)>0).sum()),
                  m0_slopes=old[["window","variable","slope"]].to_dict("records"))
    if (result["wrong_order"] or not old.accepted.all() or not (slope>=0).all()
        or set(old.variable)!=set(pce.INPUTS)):
        raise ValueError(f"Investigate conflicting CFD evidence before fitting: {result}")
    return result


def compare(fits,pred,standard):
    keys = ["kind","repeat","fold","n_fit","degree","sample_id"]
    paired = pred.merge(standard,on=keys,validate="one_to_one",suffixes=("_pi","_ols"))
    if len(paired)!=len(pred) or len(pred)!=len(standard):
        raise ValueError("Incomplete pairing")
    np.testing.assert_allclose(paired.observed_C_pi,paired.observed_C_ols)
    rows = []
    for (kind,p,n),r in fits.groupby(["kind","degree","n_fit"]):
        row = dict(kind=kind,degree=p,n_fit=n,fits=len(r),qp_fits=int((r.qp_calls>0).sum()),
                   refined=int((r.refinements>0).sum()),converged=int(r.converged.sum()),
                   max_qp_iterations=int(r.iterations.max()),max_stationarity=r.stationarity.max(),
                   max_condition=r.condition.max(),min_rank=r["rank"].min(),min_ratio=r.ratio.min(),
                   max_coefficient_change=r.coefficient_change_K.max())
        for method in ("ols","pi"):
            violations = r[[method+"_"+k+"_violations" for k in "PTS"]]
            row[method+"_violating_fits"] = int((violations.sum(axis=1)>0).sum())
            row[method+"_violations"] = int(violations.sum().sum())
        rows.append(row)
    return pd.DataFrame(rows)


def run(stage):
    data,bounds = base.load_stage(stage)
    check = compatibility(data)
    standard = base.OUT/stage
    cfg = json.loads(base.SPEC.read_text())
    settings = json.loads(SPEC.read_text())
    split,plan = base.split_file(stage,data,cfg)
    ref = json.loads((standard/"provisional.json").read_text())["metadata"]
    if (ref["configuration"]!=cfg or ref["split_sha256"]!=digest(split.read_bytes())
        or ref["train_sha256"]!=plan["train_sha256"]):
        raise ValueError("Use the matching standard study")
    solver = pi.ConstrainedSolver(bounds,**{k:v for k,v in settings.items() if k!="selection"})
    models,ratios,fits,pred,training = base.evaluate(data,bounds,plan,cfg,solver=solver)
    pd.testing.assert_frame_equal(ratios,pd.read_csv(standard/"eligibility.csv"))
    old = pd.read_csv(standard/"fits.csv")
    for col in ["ratio","rank","condition"]:
        np.testing.assert_allclose(fits[col],old[col])
    scores,reps = base.summarize(fits,pred,plan)
    diagnostics = compare(fits,pred,pd.read_csv(standard/"oof.csv"))
    if diagnostics.pi_violations.sum() or not fits.converged.all():
        raise ValueError("Unresolved monotonicity or solver failure")
    cv = scores[scores.kind=="cv"].sort_values(["rmse_K","degree"])
    chosen = int(cv.iloc[0].degree)
    full = fits[fits.kind=="full"].dropna(axis=1,how="all")
    coeffs = pd.read_csv(standard/"coefficients.csv").rename(columns={"coefficient_C":"ols_C"})
    for p,m in models.items():
        sel = coeffs.degree==p
        np.testing.assert_array_equal(coeffs.loc[sel,["P","T","S"]],pce.indices(p))
        coeffs.loc[sel,"pi_C"] = m.coefficients
    coeffs["change_K"] = coeffs.pi_C-coeffs.ols_C
    paired = scores.merge(pd.read_csv(standard/"scores.csv"),on=["kind","degree","n_fit"],
                          suffixes=("_pi","_ols"),validate="one_to_one")
    paired["delta_rmse_K"] = paired.rmse_K_pi-paired.rmse_K_ols
    dest = OUT/stage
    dest.mkdir(exist_ok=True,parents=True)
    save(dest/"compatibility.json",check)
    for name,d in [("fits",fits),("training",training),("oof",pred),("repeats",reps),("full",full),
                   ("scores",scores),("comparison",paired),("diagnostics",diagnostics),("coefficients",coeffs)]:
        d.to_csv(dest/(name+".csv"),index=False)
    metadata = dict(stage=stage,train_sha256=plan["train_sha256"],split_file=str(split),
                    split_sha256=digest(split.read_bytes()),model_sha256=ref["model_sha256"],
                    regression=cfg,constraints=settings,signed_derivatives=pi.SIGNS.tolist(),
                    solver="feasible OLS or SLSQP on QR displacement",numpy=np.__version__,scipy=scipy.__version__,
                    regularization=None,cv=cv.iloc[0].to_dict(),diagnostics=full[full.degree==chosen].iloc[0].to_dict())
    models[chosen].save(dest/"provisional.json",metadata)
    print(paired[["kind","degree","n_fit","rmse_K_ols","rmse_K_pi","under_K_ols","under_K_pi"]].to_string(index=False))
    print(diagnostics.to_string(index=False))


if __name__=="__main__":
    run(sys.argv[1])
