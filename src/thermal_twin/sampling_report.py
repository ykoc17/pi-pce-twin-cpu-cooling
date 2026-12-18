"""Audit the fixed inputs, assemble training evidence and estimate elapsed cost."""
from pathlib import Path
import sys
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.spatial import Delaunay, ConvexHull
from thermal_twin import cfd, m0_report, setpoint, sampling_v1 as s
from thermal_twin.m0_plots import save
from thermal_twin.sampling_v1 import OUT, DATA, CFG, STAGES, BOUNDS, gate, batch

COLS = list(batch.COLUMNS[1:])
AXES = ["CPU power (W)","Inlet (°C)","Fan setpoint"]
BASE = cfd.ROOT/"datasets"/CFG["dataset"]
BLUE,TEAL,ORANGE,INK = "#365979","#008578","#ba5022","#1d3851"


def unit(a):
    return (a-BOUNDS[:,0])/np.ptp(BOUNDS,axis=1)


def support(train):
    dev = setpoint.load_development()
    d = unit(dev[setpoint.X].to_numpy())
    clear = unit(dev.loc[dev.observation_id.isin(gate.load(gate.CAND)["windows"]),setpoint.X].to_numpy())
    x = unit(train[COLS].to_numpy())
    q = setpoint.airflow_m3_h(train.S_fraction)
    bands = gate.load(cfd.MAPPING)["observed_bands"].values()
    frame = train.copy()
    frame["partition"] = "train"
    frame["sequence_index"] = np.arange(1,len(x)+1)
    frame["training_stage"] = [next(k for k,n in STAGES.items() if i<=n) for i in frame.sequence_index]
    frame["inside_dev_hull"] = Delaunay(d).find_simplex(x)>=0
    frame["inside_calibration_hull"] = Delaunay(clear).find_simplex(x)>=0
    frame["in_fan_band"] = np.logical_or.reduce([train.S_fraction.between(lo,hi) for lo,hi in bands])
    frame["Q_predicted_m3_h"] = q
    frame["pilot"] = frame.sample_id.isin(s.verified()["pilot_ids"])
    return frame


def panels():
    fig,axes = plt.subplots(1,2,figsize=(10.5,5),layout="constrained")
    for ax in axes:
        ax.spines[["top","right"]].set_visible(False)
        ax.grid(axis="y",color="#dee6ec")
        ax.set_axisbelow(True)
    return fig,axes


def design_report():
    train = pd.DataFrame(batch.read_design(DATA/"train.csv"))
    frame = support(train)
    frame.to_csv(OUT/"support.csv",index=False)
    dev = setpoint.load_development()[setpoint.X].to_numpy()
    print("Development hull volume fraction",ConvexHull(unit(dev)).volume)
    q = pd.read_csv(OUT/"quality.csv")
    start = 0
    for stage,n in STAGES.items():
        a = frame.iloc[:n]
        print(stage,a[["inside_dev_hull","inside_calibration_hull","in_fan_band"]].sum().tolist())
        fig,axes = plt.subplots(1,3,figsize=(11,4.7),layout="constrained")
        for ax,(i,j) in zip(axes,s.PAIR):
            for part,c,label in [(a.iloc[:start],BLUE,"Retained"),(a.iloc[start:],TEAL,"Added")]:
                if len(part):
                    ax.scatter(part[COLS[i]],part[COLS[j]],s=21,c=c,label=label)
            for direction,k in zip(("x","y"),(i,j)):
                getattr(ax,"set_"+direction+"lim")(*BOUNDS[k])
                getattr(ax,"set_"+direction+"label")(AXES[k])
            ax.set_box_aspect(1)
            ax.grid(color="#e6ebef",lw=.6)
            ax.set_axisbelow(True)
        handles,labels = axes[0].get_legend_handles_labels()
        fig.legend(handles,labels,ncols=2,loc="outside lower center",frameon=False)
        fig.suptitle(f"Stage {stage}   |   {n} training points    ·    {n-start} new",color=INK,weight="bold")
        save(fig,OUT,f"stage_{stage}")
        start = n
    fig,axes = panels()
    for ax,k,label in zip(axes,("CD","min_distance"),("Centered discrepancy","Minimum distance in unit cube")):
        for method,color in [("nested",TEAL),("Sobol",BLUE)]:
            v = q.loc[q.method==method]
            ax.plot(v.n,v[k],"o-",lw=2,color=color,label="Nested LHS" if method=="nested" else "Scrambled Sobol")
        ax.set(xlabel="Cumulative samples",ylabel=label,xticks=list(STAGES.values()))
        ax.legend(frameon=False)
    save(fig,OUT,"quality")
    fig,axes = panels()
    for ax,(i,j) in zip(axes,[(0,2),(1,2)]):
        h = ConvexHull(dev[:,[i,j]])
        ax.fill(dev[h.vertices,i],dev[h.vertices,j],color="#e1e9ee",label="Projected hull")
        ax.scatter(dev[:,i],dev[:,j],color=BLUE,s=45,marker="s",label="Development")
        for block,color,label in [(frame.iloc[:50],TEAL,"Stage A"),(frame[frame.pilot],ORANGE,"Pilot")]:
            ax.scatter(block[COLS[i]],block[COLS[j]],color=color,s=48 if label=="Pilot" else 20,label=label)
        ax.set(xlabel=AXES[i],ylabel=AXES[j])
    fig.legend(*axes[0].get_legend_handles_labels(),loc="outside lower center",ncols=4,frameon=False)
    save(fig,OUT,"support")


def thermal_flags(peak,limit):
    return dict(demo_limit_C=limit,thermal_limit_exceeded=None if limit is None else bool(peak>limit))


def extract(row,entry,snapshot, *, partition="train"):
    if partition not in ("train","test") or row.get("partition",partition)!=partition:
        raise ValueError("Unexpected partition")
    sample = {k:row[k] for k in batch.COLUMNS}
    if entry["sample"]!=sample or entry["position"]!=row["sequence_index"] or entry["partition"]!=partition:
        raise ValueError("Mismatched sample")
    meta = dict(**row,model_id=snapshot["version"],model_sha256=cfd.digest(gate.SPEC.read_bytes()),
                run_id=entry.get("run_id"),config_hash=entry.get("config_hash"),status=entry["status"],
                runtime_s=entry.get("runtime_s"),numerically_valid=False,error=entry.get("error"))
    if entry["status"]!="success":
        return meta
    folder = cfd.ROOT/partition/entry["config_hash"]/entry["run_id"]
    run = gate.load(folder/"run.json")
    summary = gate.load(folder/"summary.json")
    job = dict(snapshot["model"],inputs=cfd.point(**{k:sample[k] for k in COLS}))
    if (run["job"]!=job or cfd.digest(job)!=entry["config_hash"] or run["status"]!="success"
        or run["outputs"]!=entry["outputs"] or not all(run["quality"].values())):
        raise ValueError("Unverified CFD run")
    m0_report.check_balance(summary)
    res = run["outputs"]
    inlet = summary["inputs"]["inlet_m2"]
    q = row["Q_predicted_m3_h"]
    p = row["P_W"]/18
    np.testing.assert_allclose([entry["Q_m3_h"],res["Q_server_m3_h"],res["u_inlet_m_s"],
                                res["CPU1_W"],res["CPU2_W"],res["T_max_C"]],
                               [q,q/9,q/(9*3600*inlet),p,p,max(res["CPU1_max_C"],res["CPU2_max_C"])],rtol=1e-8)
    for k in ("CPU1_max_C","CPU2_max_C","T_max_C","outlet_C","dp_Pa"):
        np.testing.assert_allclose(res[k],{**summary["temperatures"],**summary["results"]}[k])
    meta.update(res)
    meta.update(numerically_valid=True,delta_p_CFD_Pa=res["dp_Pa"],inlet_area_m2=inlet,
                max_residual_100=summary["last100_residual"],dp_drift_Pa=summary["dp_drift_Pa"],
                max_span_100_K=max(summary["last_100_span_K"].values()),
                max_region_imbalance_W=max(map(abs,summary["regional_imbalance_W"].values())),
                max_interface_error_W=max(map(abs,summary["interface_error_W"].values())),
                **thermal_flags(res["T_max_C"],CFG["demo_limit_C"]))
    return meta


def budget(timing):
    seconds = timing["elapsed_s"]/10
    last = 0
    rows = []
    for stage,n in STAGES.items():
        rows.append(dict(stage=stage,n=n,added=n-last,increment_h=(n-last)*seconds/3600,
                         cumulative_h=n*seconds/3600,remaining_h=(n-10)*seconds/3600,
                         with_deferred_test_h=(n+50)*seconds/3600))
        last = n
    return pd.DataFrame(rows)


def pilot_report():
    lock = s.verified()
    snap = gate.check()
    train = support(pd.DataFrame(batch.read_design(DATA/"train.csv")))
    manifest = gate.load(BASE/"train/manifest.json")
    rows = [extract(row,manifest[row["sample_id"]],snap) for row in train[train.pilot].to_dict("records")]
    results = pd.DataFrame(rows)
    results.to_csv(OUT/"pilot.csv",index=False)
    if set(results.sample_id)!=set(lock["pilot_ids"]) or not results.numerically_valid.all():
        raise ValueError("Pilot incomplete. Preserve failed attempts.")
    budget(gate.load(OUT/"timing.json")).to_csv(OUT/"budget.csv",index=False)
    fig,(ax,bx) = panels()
    for panel,y,label in [(ax,results.T_max_C,"Peak temperature (°C)"),
                          (bx,results.T_max_C-results.T_inlet_C,"Peak rise above inlet (K)")]:
        pts = panel.scatter(results.P_W,y,c=results.S_fraction,cmap="viridis",s=74,
                            vmin=BOUNDS[2,0],vmax=BOUNDS[2,1],edgecolor=INK,lw=.6)
        for i,v in enumerate(y):
            panel.annotate(results.sample_id.iloc[i][-2:],(results.P_W.iloc[i],v),
                           xytext=(5,-10 if results.sample_id.iloc[i]=="tr003" else 4),textcoords="offset points",fontsize=9)
        panel.set(xlabel="Total CPU power (W)",ylabel=label)
        panel.margins(.13)
    fig.colorbar(pts,ax=[ax,bx],label="Fan setpoint S")
    save(fig,OUT,"pilot")


if __name__=="__main__":
    {"design":design_report,"pilot":pilot_report}[sys.argv[1]]()
