"""Screened development-only power sharing study. No raw history or workload input."""
from pathlib import Path
import numpy as np
import pandas as pd

from thermal_twin import cfd, setpoint

OUT = Path("results/power_split")
CONFIG = Path("configs/cfd/power_split.json")
KEY = "observation_id"
P,T,S = setpoint.X


def observations():
    d = setpoint.load_development().set_index(KEY)
    screen = pd.read_csv("data/derived/workload/development.csv").set_index(KEY)
    sockets = pd.read_csv("results/workload/sockets.csv")
    if not screen.index.is_unique or set(screen.index)!=set(d.index) or set(sockets[KEY])!=set(d.index):
        raise ValueError("Development releases disagree")
    d = d[["case_id","operating_period_id",P,T,S,"tunnel_airflow_m3_h",setpoint.TARGET_COLUMN]].copy()
    screen = screen.loc[d.index]
    np.testing.assert_allclose(d[["case_id",P,T,S]],screen[["case_id",P,T,S]])
    d[["classification","max_hot_fraction"]] = screen[["classification","max_hot_fraction"]]
    if sockets.duplicated([KEY,"server","position"]).any():
        raise ValueError("Duplicate socket")
    pairs = sockets.pivot(index=[KEY,"case_id","server"],columns="position",
                          values=["power_W","temp_C","frequency_GHz"])
    pairs.columns = [f"cpu{i}_{v}" for v,i in pairs.columns]
    pairs = pairs.reset_index()
    if (not (pairs.groupby(KEY).size()==9).all() or pairs.isna().any().any()
            or set(pairs.server)!=set(range(1,10))
            or not pairs.case_id.eq(pairs[KEY].map(d.case_id)).all()):
        raise ValueError("Expected complete nine-server windows")
    for row in pairs.itertuples():
        for i in (1,2):
            for kind in ("temp_C","power_W"):
                signal = f"cpu_{kind}__srv{row.server}_cpu{i}"
                np.testing.assert_allclose(getattr(row,f"cpu{i}_{kind}"),screen.at[row.observation_id,signal])
    pairs["classification"] = pairs[KEY].map(d.classification)
    pairs["server_W"] = pairs.cpu1_power_W+pairs.cpu2_power_W
    pairs["server_relative_to_equal"] = 9*pairs.server_W/pairs[KEY].map(d[P])
    pairs["alpha"] = pairs.cpu1_power_W/(pairs.cpu1_power_W+pairs.cpu2_power_W)
    pairs["gap_C"] = pairs.cpu2_temp_C-pairs.cpu1_temp_C
    pairs["clock_gap_GHz"] = pairs.cpu1_frequency_GHz-pairs.cpu2_frequency_GHz
    group = pairs.groupby(KEY)
    for col in ("cpu1_power_W","cpu2_power_W","cpu1_temp_C","cpu2_temp_C","gap_C","clock_gap_GHz"):
        d[col] = group[col].mean()
        d[col+"_sd"] = group[col].std()
    d["server_share_sd"] = group.alpha.std()
    d["alpha"] = 9*d.cpu1_power_W/d[P]
    d["position_max_C"] = d[["cpu1_temp_C","cpu2_temp_C"]].max(axis=1)
    np.testing.assert_allclose((d.cpu1_power_W+d.cpu2_power_W)*9,d[P])
    np.testing.assert_allclose(d.alpha,screen.alpha)
    np.testing.assert_allclose(d[setpoint.TARGET_COLUMN],group[["cpu1_temp_C","cpu2_temp_C"]].max().max(axis=1))
    return d,pairs


def fit(d):
    slope,offset = np.polyfit(d[P],d.alpha,1)
    return dict(cases=sorted(map(int,d.case_id.unique())),windows=d.index.tolist(),
                range_W=[float(d[P].min()),float(d[P].max())],
                M2=dict(alpha=float(d.alpha.mean())),
                M3=dict(offset=float(offset),per_W=float(slope)))


def cv(d):
    rows = []
    folds = {}
    for case,test in d.groupby("case_id"):
        model = fit(d[d.case_id!=case])
        folds[str(case)] = model
        for sid,r in test.iterrows():
            p = r[P]
            predictions = dict(M1=.5,M2=model["M2"]["alpha"],
                               M3=model["M3"]["offset"]+p*model["M3"]["per_W"])
            for name,a in predictions.items():
                lo,hi = model["range_W"]
                rows.append(dict(case_id=case,observation_id=sid,model=name,P_W=p,
                                 outside_training_P=not lo<=p<=hi,observed=r.alpha,predicted=a,
                                 error_alpha=a-r.alpha,error_W=(a-r.alpha)*p/9))
    return pd.DataFrame(rows),folds


def estimate():
    OUT.mkdir(exist_ok=True,parents=True)
    d,pairs = observations()
    d.to_csv(OUT/"windows.csv")
    pairs.to_csv(OUT/"servers.csv",index=False)
    clean = d[d.classification=="no apparent"]
    cfd.save(CONFIG,fit(clean))
    metrics = []
    for label,sub in (("primary",clean),("no_hot_samples",clean[clean.max_hot_fraction==0]),("all_diagnostic",d)):
        pred,folds = cv(sub)
        pred.to_csv(OUT/(label+"_predictions.csv"),index=False)
        cfd.save(OUT/(label+"_fits.json"),dict(full=fit(sub),folds=folds))
        for name,g in pred.groupby("model"):
            row = dict(sample=label,model=name,n=len(g))
            for col in ("error_W","error_alpha"):
                errors = g[col]
                by_case = np.sqrt(errors.pow(2).groupby(g.case_id).mean())
                row[col+"_mean_case_rmse"] = by_case.mean()
                row[col+"_pooled_rmse"] = np.sqrt(errors.pow(2).mean())
                row[col+"_mae"] = errors.abs().mean()
                for case,val in by_case.items():
                    row[f"{col}_case{case}_rmse"] = val
            metrics.append(row)
    pd.DataFrame(metrics).to_csv(OUT/"scores.csv",index=False)
    cols = [P,T,S,"tunnel_airflow_m3_h",setpoint.TARGET_COLUMN,"gap_C","clock_gap_GHz"]
    cor = {"all":d[cols].corrwith(d.alpha),"screen_negative":clean[cols].corrwith(clean.alpha)}
    for name,g in (("after_linear_P",clean),("after_linear_P_without_case5",clean[clean.case_id!=5])):
        residuals = g[cols[1:]+["alpha"]].apply(lambda y:y-np.polyval(np.polyfit(g[P],y,1),g[P]))
        cor[name] = residuals[cols[1:]].corrwith(residuals.alpha)
    pd.DataFrame(cor).to_csv(OUT/"thermal.csv")
    # Omit the middle power band and its entire experimental case when predicting it.
    checks = []
    for sid,row in clean[clean[P].between(700,1200)].iterrows():
        train = clean[(clean.case_id!=row.case_id)&~clean[P].between(700,1200)]
        model = fit(train)
        p = row[P]
        for key,a in (("M1",.5),("M2",model["M2"]["alpha"]),
                      ("M3",model["M3"]["offset"]+p*model["M3"]["per_W"])):
            checks.append(dict(observation_id=sid,model=key,training=" ".join(train.index),
                               measured=row.alpha,predicted=a,error_W=(a-row.alpha)*p/9))
    pd.DataFrame(checks).to_csv(OUT/"middle_band.csv",index=False)
    cfd.save(OUT/"provenance.json",dict(files={str(path):cfd.digest(path.read_bytes()) for path in
             (Path("data/derived/setpoint/development.csv"),Path("data/derived/workload/development.csv"),
              Path("results/workload/sockets.csv"),CONFIG)},unit="steady window",case_weight="equal in mean RMSE",
             screen="no apparent",power_unit="W",alpha="sum CPU1 W / total CPU W"))
    d.groupby("classification")[[P,"alpha","cpu1_power_W","cpu2_power_W","server_share_sd",
                                 "clock_gap_GHz","gap_C"]].agg(["size","mean","min","max"]).to_csv(OUT/"groups.csv")


if __name__=="__main__":
    estimate()
