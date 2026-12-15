"""Offline workload feasibility study. No deployed workload-to-power interface."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

from configs.data_config import DEFAULT_DATA_PATH, SETPOINT, WORKLOAD_COLUMN
from thermal_twin.airflow import metrics
from thermal_twin.experimental import CPU_COLUMNS, CPU_POWERS, INLET, POWER, FLOW, TARGET_COLUMN, SPLIT
from thermal_twin.setpoint import DATA, load_dataset, load_development

RULES = Path("configs/experiments/workload.json")
OUT = Path("results/workload")
DEST = DATA.parent / "workload"
LEVEL = "nominal_proxy_fraction"
FREQ = "cpu_freq_Hz__mean"
UTIL = [f"cpu_utilisation_pct__srv{i}" for i in range(1, 10)]
CLOCK = [c.replace("cpu_temp_C", "cpu_freq_Hz")+"_mean" for c in CPU_COLUMNS]
CLEAR = "no apparent"
DIAGNOSTICS = {"temperature": [TARGET_COLUMN], "cooling": [INLET, SETPOINT],
               "frequency": ["mean_GHz"], "socket_frequency": ["socket_mean_GHz"]}
CANDIDATES = ("linear", "quadratic", "idle_power", "piecewise", *DIAGNOSTICS)


def proxy(percent, levels):
    """Nearest protocol band, only for steady means with unambiguous membership."""
    distances = np.abs(np.asarray(levels) - percent/100)
    return float(levels[distances.argmin()]) if distances.min() < .125 else np.nan


def classify(frame, raw, rules, role):
    rows, sockets = [], []
    for _, obs in frame.iterrows():
        window = raw.loc[raw.case_id.eq(obs.case_id) &
                         raw.time_local.between(obs.start_time, obs.end_time)]
        if len(window) != obs.sample_count:
            raise ValueError(f"Window mismatch: {obs.observation_id}")
        channels = [WORKLOAD_COLUMN, *UTIL, FREQ, *CLOCK]
        means = window[channels].mean(skipna=False)
        level = proxy(means[WORKLOAD_COLUMN], rules["levels"])
        temps = window[list(CPU_COLUMNS)].to_numpy()
        count = (temps >= rules["screen_C"]).mean(axis=0)
        hot = count >= rules["persistent_fraction"]
        freq = means[CLOCK].to_numpy(float)/1e9
        watts = obs[list(CPU_POWERS)].to_numpy(float)
        peer = np.arange(18) ^ 1
        deficit = ((freq <= freq[peer]*(1-rules["paired_deficit"])) &
                   (watts <= watts[peer]*(1-rules["paired_deficit"])))
        uncertain = (not np.isfinite(means).all() or not np.isfinite(level)
                     or any(proxy(2*u,rules["levels"]) != level for u in means[UTIL]))
        strong = hot & deficit & (level > 0)
        labels = np.select([strong, hot, (count > 0) & deficit],
                           ["strong", "suspected", "indeterminate"], default=CLEAR)
        label = next(k for k in ["strong","suspected","indeterminate",CLEAR] if k in labels)
        if uncertain:
            label = "indeterminate"
        record = dict(obs)
        record.update(means.to_dict())
        record.update({LEVEL:level, "commanded_fraction":np.nan,
                       "utilisation_ratio":means[WORKLOAD_COLUMN]/100,
                       "server_mean_pct":means[UTIL].mean(), "socket_mean_GHz":freq.mean(),
                       "mean_GHz":means[FREQ]/1e9, "classification":label,
                       "persistent_sockets":int(hot.sum()), "strong_sockets":int(strong.sum()),
                       "max_hot_fraction":count.max(), "ambiguous_workload":uncertain,
                       "calibration_candidate":role=="development" and label==CLEAR,
                       "validation_candidate":role=="held_out" and label==CLEAR,
                       "alpha":watts[::2].sum()/obs[POWER],
                       "gap_C":temps[:,1::2].mean()-temps[:,::2].mean()})
        rows.append(record)
        for j, cpu in enumerate(CPU_COLUMNS):
            sockets.append(dict(observation_id=obs.observation_id,case_id=obs.case_id,
                level=level, server=j//2+1, position=j%2+1, cpu=cpu, temp_C=obs[cpu],
                frequency_GHz=freq[j], power_W=watts[j], hot_fraction=count[j],
                paired_deficit=deficit[j], classification=labels[j],
                alpha_server=watts[j//2*2]/(watts[j]+watts[peer[j]])))
    return pd.DataFrame(rows), pd.DataFrame(sockets)


def _fit(data, kind):
    x, y = data[LEVEL].to_numpy(), data[POWER].to_numpy()
    if kind == "piecewise":
        return {"knots": data.groupby(LEVEL)[POWER].mean().reset_index().values.tolist()}
    if kind == "idle_power":
        idle = y[x==0].mean()
        (a,b),_ = curve_fit(lambda z,a,b: idle+a*z**b, x,y,p0=(1200,1),bounds=(0.0001,np.inf))
        return {"idle":idle,"a":a,"b":b}
    design = _design(data, kind)
    beta,_,rank,_ = np.linalg.lstsq(design,y,rcond=None)
    if rank != design.shape[1]:
        raise ValueError("Unidentified design")
    return {"beta":beta.tolist()}


def _design(data, kind):
    x = data[LEVEL].to_numpy()
    extra = [x*x] if kind=="quadratic" else [data[c] for c in DIAGNOSTICS.get(kind,[])]
    if kind in DIAGNOSTICS:
        extra = [x*x, *extra]
    return np.column_stack([np.ones(len(x)),x,*extra])


def _predict(spec, data):
    x = data[LEVEL].to_numpy()
    lo,hi = spec["bounds"]
    if not np.all(np.isfinite(x) & (x>=lo) & (x<=hi)):
        raise ValueError("Outside supported proxy range")
    if "knots" in spec:
        return np.interp(x,*np.array(spec["knots"]).T)
    if "idle" in spec:
        return spec["idle"]+spec["a"]*x**spec["b"]
    return _design(data,spec["kind"]) @ spec["beta"]


def score(y, pred):
    if np.ptp(y) == 0:
        error = pred-y
        return dict(n=len(y), R2=None, MAE=abs(error).mean(), RMSE=np.sqrt(np.mean(error**2)),
                    bias=error.mean(), max_abs=abs(error).max())
    return metrics(y, pred)


def study(data):
    specs, scores, folds = {}, [], []
    for kind in CANDIDATES:
        def fit(train):
            return dict(kind=kind,bounds=[train[LEVEL].min(),train[LEVEL].max()],**_fit(train,kind))
        spec = specs[kind] = fit(data)
        if kind not in DIAGNOSTICS:
            grid = pd.DataFrame({LEVEL:np.linspace(*spec["bounds"],501)})
            curve = _predict(spec,grid)
            spec.update(positive=bool((curve>0).all()), increasing=bool((np.diff(curve)>0).all()))
        y = data[POWER].to_numpy()
        pred = np.empty(len(data))
        for case in sorted(data.case_id.unique()):
            test = data.case_id.eq(case)
            pred[test] = _predict(fit(data.loc[~test]),data.loc[test])
            folds.append(dict(model=kind,case=int(case),**score(y[test],pred[test])))
        data[f"{kind}_oof_W"] = pred
        scores.append(dict(model=kind,mean_case_RMSE=np.mean([r["RMSE"] for r in folds if r["model"]==kind]),
                           max_relative_pct=100*np.max(abs(pred-y)/y),**metrics(y,pred)))
    return specs,pd.DataFrame(scores),pd.DataFrame(folds)


def save(frame,name):
    frame.to_csv(OUT/f"{name}.csv",index=False,float_format="%.12g")


def main():
    from thermal_twin.workload_plots import figures

    OUT.mkdir(exist_ok=True)
    DEST.mkdir(exist_ok=True)
    rules = json.loads(RULES.read_text())
    raw = load_dataset()
    dev = load_development()
    history = raw.loc[raw.case_id.isin(dev.case_id)].copy()
    audit = history[["case_id","time_local",WORKLOAD_COLUMN,FREQ]].copy()
    audit["available_server_mean_pct"] = history[UTIL].mean(axis=1)
    audit["server_count"] = history[UTIL].count(axis=1)
    audit["available_socket_mean_Hz"] = history[CLOCK].mean(axis=1)
    audit["socket_count"] = history[CLOCK].count(axis=1)
    if not np.allclose(audit[WORKLOAD_COLUMN],2*audit.available_server_mean_pct):
        raise ValueError("Recheck reported utilisation scaling")
    save(audit,"channel_audit")
    windows, cpus = classify(dev,history,rules,"development")
    clean = windows.loc[windows.calibration_candidate].copy()
    specs,scores,folds = study(clean)
    interpolation = []
    interior = clean[LEVEL].eq(.25)
    for name in ("linear", "piecewise"):
        model = dict(kind=name,bounds=[0,.5],**_fit(clean.loc[~interior],name))
        guess = _predict(model,clean.loc[interior])
        interpolation.append(dict(model=name,omitted=.25,
                                  **score(clean.loc[interior,POWER].to_numpy(),guess)))
    save(pd.DataFrame(interpolation),"interpolation")
    save(scores,"scores")
    sensitivity = []
    for threshold in (93,94,95):
        for fraction in (.25,.5,.75):
            alt,_ = classify(dev,history,{**rules,"screen_C":threshold,"persistent_fraction":fraction},
                             "development")
            sensitivity.append(dict(screen_C=threshold,fraction=fraction,
                                    **alt.classification.value_counts().to_dict()))
    save(pd.DataFrame(sensitivity).fillna(0),"screen_sensitivity")
    contrasts = []
    for threshold in (.05,.10,.15,.20):
        flags,_ = classify(dev,history,{**rules,"paired_deficit":threshold},"development")
        contrasts.append(dict(deficit=threshold,**flags.classification.value_counts().to_dict()))
    save(pd.DataFrame(contrasts).fillna(0),"deficit_sensitivity")
    save(folds,"folds")
    save(cpus,"sockets")
    save(cpus.groupby(["case_id","level","position"])[["temp_C","frequency_GHz","power_W"]]
         .mean().reset_index(),"case_position")
    reference = cpus.sort_values("temp_C").groupby(["level","cpu"]).head(1)
    save(reference,"coolest_observed")
    contrasts = cpus.merge(reference[["level","cpu","temp_C","frequency_GHz","power_W"]],
                           on=["level","cpu"],suffixes=("","_reference"))
    for channel in ("temp_C","frequency_GHz","power_W"):
        contrasts["delta_"+channel] = contrasts[channel]-contrasts[channel+"_reference"]
    save(contrasts,"matched_sockets")
    save(windows.groupby(["case_id",LEVEL,"classification"]).size().reset_index(name="n"),"counts")
    save(clean.groupby(LEVEL)[[POWER,INLET,SETPOINT,FLOW,TARGET_COLUMN,"mean_GHz","alpha"]]
         .agg(["min","mean","max","std"]).reset_index(),"support")
    split = []
    for kind in ("equal","constant","linear"):
        for case,g in clean.groupby("case_id"):
            train = clean.loc[clean.case_id!=case]
            estimate = .5 if kind=="equal" else train.alpha.mean()
            if kind=="linear":
                estimate = np.polyval(np.polyfit(train[LEVEL],train.alpha,1),g[LEVEL])
            for i,err in (estimate-g.alpha).items():
                split.append(dict(case=case,model=kind,observation_id=g.at[i,"observation_id"],
                                  error_alpha=err,error_W=err*g.at[i,POWER]/9))
    save(pd.DataFrame(split),"split")
    residual = clean.piecewise_oof_W-clean[POWER]
    clean["level_error_W"] = residual
    save(clean[["level_error_W",TARGET_COLUMN,INLET,SETPOINT,"mean_GHz",LEVEL]].corr()
         .reset_index(),"residual_correlations")
    meta = dict(status="NO-GO: diagnostics only",rules=rules,
                units="proxy fraction, W, degree C, GHz, setpoint fraction",
                coefficient_order="intercept, proxy, optional proxy squared, then diagnostic fields",
                diagnostic_fields=DIAGNOSTICS, error="prediction minus measurement in W",
                exclusions="suspected, strong or indeterminate",models=specs,
                training_ids=clean.observation_id.tolist(),cases=sorted(clean.case_id.unique().tolist()),
                method="OLS or idle-anchored nonlinear LS or level means. One steady window per row.",
                definition="nearest documented band to measured utilisation ratio; no command log",
                sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                        [RULES,SPLIT,DEFAULT_DATA_PATH,DATA/"development.csv"]})
    (OUT/"models.json").write_text(json.dumps(meta,indent=2,allow_nan=False)+"\n")
    figures(windows,cpus,history,clean,OUT)
    # Apply unchanged criteria only after development analyses. No holdout scoring.
    held = pd.read_csv(DATA/"held_out.csv")
    if set(held.case_id)!=set(json.loads(SPLIT.read_text())["held_out"]):
        raise ValueError("Holdout mismatch")
    reserved, detail = classify(held,raw.loc[raw.case_id.isin(held.case_id)],rules,"held_out")
    for role,frame in [("development",windows),("held_out",reserved),("screened_development",clean),
                       ("screened_held_out",reserved.loc[reserved.validation_candidate]),
                       ("held_out_sockets",detail)]:
        frame.to_csv(DEST/f"{role}.csv",index=False,float_format="%.12g")


if __name__=="__main__":
    main()
