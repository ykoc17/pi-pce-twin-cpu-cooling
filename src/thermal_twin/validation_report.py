"""Audit predictions against the pre-score freeze before joining any targets."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from thermal_twin import validation_v1 as gate, cfd, setpoint as sp, workload as w
from thermal_twin.validation_v1 import OUT, ID, IDS, MODES, OBS, PRED, load
from thermal_twin.m0_plots import save

SENSOR = "server_outlet_temp_C__mean"
HELD = sp.DATA/"held_out.csv"
SCREEN = w.DEST/"held_out.csv"


def predictions():
    snap = gate.check()
    q = pd.read_csv(HELD,usecols=[ID,sp.FLOW]).set_index(ID)[sp.FLOW]
    rows = []
    for mode in MODES:
        for sid,x in gate.design().iterrows():
            rec = load(OUT/mode/(sid+".json"))
            args = dict(S_fraction=float(x[sp.SETPOINT])) if mode=="primary" else dict(Q_m3_h=float(q.at[sid]))
            point = cfd.point(float(x[sp.POWER]),float(x[sp.INLET]),**args)
            expected = dict(snap["model"],inputs=point)
            if mode!="primary":
                expected["mapping_sha256"] = None
            if (rec["job"]!=expected or rec["config_hash"]!=cfd.digest(expected)
                or rec["status"]!="success" or not rec["quality"] or not all(rec["quality"].values())):
                raise ValueError(f"Unverified record {sid} {mode}")
            y = rec["outputs"]
            np.testing.assert_allclose([y["T_max_C"],y["CPU1_W"],y["CPU2_W"],y["Q_server_m3_h"]],
                  [max(y["CPU1_max_C"],y["CPU2_max_C"]),point["P_W"]/18,point["P_W"]/18,point["Q_m3_h"]/9])
            rows.append(dict(observation_id=sid,mode=mode,run_id=rec["run_id"],runtime_s=rec["runtime_s"],
                             inside_hull=x.inside_hull,**point,**y))
    return pd.DataFrame(rows)


def measurements():
    gate.check()
    d = pd.read_csv(HELD,parse_dates=["start_time","end_time"]).set_index(ID)
    labels = pd.read_csv(SCREEN,usecols=[ID,"case_id","classification","start_time","end_time"],
                         parse_dates=["start_time","end_time"]).set_index(ID)
    pd.testing.assert_frame_equal(d[["case_id","start_time","end_time"]],labels.drop(columns="classification"))
    if list(d.index)!=IDS or not d.case_id.eq(4).all() or not labels.classification.isin(gate.GROUPS["all"]).all():
        raise ValueError("Unexpected validation release")
    np.testing.assert_allclose(d[sp.X],gate.design()[sp.X],rtol=1e-10)
    d["classification"] = labels.classification
    channels = [*sp.X,*w.CPU_COLUMNS,sp.FLOW,SENSOR,sp.PRESSURE]
    raw = pd.read_csv(w.DEFAULT_DATA_PATH,usecols=["time_local","case_id",*channels,
                      w.WORKLOAD_COLUMN,*w.UTIL,w.FREQ,*w.CLOCK],parse_dates=["time_local"])
    screened,_ = w.classify(d.reset_index(),raw.loc[raw.case_id==4],load(gate.SPEC)["snapshot"]["screen"],"held_out")
    if not screened.set_index(ID).classification.equals(d.classification):
        raise ValueError("Throttling screen changed")
    raw = raw.loc[raw.case_id==4].set_index("time_local")
    for sid,row in d.iterrows():
        a = raw.loc[row.start_time:row.end_time,channels]
        if (len(a)!=row.sample_count or not a.index.equals(pd.date_range(row.start_time,row.end_time,freq="5min"))
            or not np.isfinite(a.to_numpy()).all()):
            raise ValueError(f"Incomplete validation window {sid}")
        means = a.mean()
        np.testing.assert_allclose(means.drop(SENSOR),row[means.drop(SENSOR).index].to_numpy(float))
        d.loc[sid,"server_outlet_C"] = means[SENSOR]
        np.testing.assert_allclose(means[list(w.CPU_COLUMNS)].max(),row[sp.TARGET_COLUMN])
        for i in (1,2):
            d.loc[sid,f"position{i}_C"] = means[list(w.CPU_COLUMNS[i-1::2])].mean()
    return d[["case_id","operating_period_id","start_time","end_time","sample_count",
              "classification",sp.FLOW,sp.PRESSURE,*OBS.values()]]


def report():
    pred = predictions()
    data = pred.join(measurements(),on=ID,validate="many_to_one")
    for k,target in OBS.items():
        data[k+"_error_K"] = data[PRED[k]]-data[target]
    data["flow_error_m3_h"] = data.Q_m3_h-data[sp.FLOW]
    a,b = [data[data["mode"]==m].set_index(ID) for m in MODES]
    delta = a[["classification","P_W","S_fraction","Q_m3_h",sp.FLOW,"flow_error_m3_h","peak_error_K"]].copy()
    delta["measured_flow_error_K"] = b.peak_error_K
    delta["mapping_shift_K"] = a.T_max_C-b.T_max_C
    np.testing.assert_allclose(delta.mapping_shift_K+delta.measured_flow_error_K,delta.peak_error_K)
    summary = gate.scores(data)
    paths = [gate.SPEC,HELD,SCREEN,w.DEFAULT_DATA_PATH,Path(__file__),Path(__file__).with_name("validation_flow.py"),
             *[OUT/m/(s+".json") for m in MODES for s in IDS]]
    manifest = dict(hashes={str(p):cfd.digest(p.read_bytes()) for p in paths},
                    peak_increases_with_observed_load=bool(a.sort_values("P_W").T_max_C.is_monotonic_increasing),
                    primary_runs=len(a),diagnostic_runs=len(b),cases=1)
    for name,frame in [("primary",a),("measured_flow",b),("decomposition",delta),("metrics",summary)]:
        path = OUT/(name+".csv")
        content = frame.to_csv(index=name!="metrics",float_format="%.12g")
        if path.exists() and path.read_text()!=content:
            raise ValueError("Existing validation scores differ")
        path.write_text(content)
        manifest["hashes"][str(path)] = cfd.digest(path.read_bytes())
    cfd.save(OUT/"manifest.json",manifest)
    plots(a,b)


def plots(a,b):
    blue,orange,ink = "#006c82","#c55a23","#28455a"
    labels = [s[-2:] for s in IDS]
    series = [(a,blue,"o","Mapped flow"),(b,orange,"x","Measured flow")]
    def panels():
        fig,axes = plt.subplots(1,2,figsize=(10.5,5.25),layout="constrained")
        for ax in axes:
            ax.spines[["top","right"]].set_visible(False)
            ax.grid(axis="y",color="#dee6ec")
            ax.set_axisbelow(True)
        return fig,axes
    fig,(ax,bx) = panels()
    lim = [min(a[OBS["peak"]].min(),a.T_max_C.min(),b.T_max_C.min())-4,
           max(a[OBS["peak"]].max(),a.T_max_C.max(),b.T_max_C.max())+4]
    ax.plot(lim,lim,"--",color=ink,lw=1)
    bx.axhline(0,color=ink,lw=1)
    for d,c,m,l in series:
        ax.scatter(d[OBS["peak"]],d.T_max_C,color=c,marker=m,label=l,s=68)
        bx.scatter(labels,d.peak_error_K,color=c,marker=m,s=65)
    ax.set(xlim=lim,ylim=lim,xlabel="Observed rack maximum (°C)",ylabel="Modeled maximum (°C)",title="Case 4   |   Peak parity")
    ax.legend(frameon=False)
    bx.set(title="Signed peak errors",xlabel="Steady window (ss_00…)",ylabel="Prediction − observation (K)")
    bx.margins(x=.16)
    save(fig,OUT,"parity")
    fig,(ax,bx) = panels()
    for d,c,m,l in series:
        e = np.sort(d.peak_error_K)
        ax.step(np.r_[-1,e,max(a.peak_error_K.max(),b.peak_error_K.max())+1],
                [0,.25,.5,.75,1,1],where="post",color=c,marker=m,markevery=[1,2,3,4],label=l)
    ax.set(xlabel="Signed peak error (K)",ylabel="Cumulative fraction",title="Empirical distribution",ylim=(0,1.08))
    ax.legend(frameon=False,loc="lower right")
    x = np.arange(4)
    for i,(k,c) in enumerate([("CPU1",blue),("CPU2",orange)]):
        bx.bar(x+(i-.5)*.34,a[k+"_error_K"],.34,color=c,label=k)
    bx.axhline(0,color=ink,lw=1)
    bx.set(xticks=x,xticklabels=labels,xlabel="Steady window (ss_00…)",ylabel="Error vs position mean (K)",title="Mapped flow   |   CPU positions")
    bx.legend(frameon=False)
    save(fig,OUT,"distribution")
    fig,axes = plt.subplots(1,3,figsize=(11,4.7),sharey=True,layout="constrained")
    for ax,k,label in zip(axes,sp.X,["Total CPU power (W)","Inlet (°C)","Setpoint fraction"]):
        ax.axhline(0,color=ink,lw=1)
        for d,c,m,l in series:
            ax.scatter(gate.design()[k],d.peak_error_K,color=c,marker=m,s=60,label=l)
        ax.set_xlabel(label)
        ax.ticklabel_format(axis="x",useOffset=False)
        ax.spines[["top","right"]].set_visible(False)
    axes[0].set_ylabel("Signed peak error (K)")
    axes[0].legend(frameon=False)
    save(fig,OUT,"inputs")
    fig,(ax,bx) = panels()
    ax.plot(labels,a[sp.FLOW],"o-",color=ink,label="Measured")
    ax.plot(labels,a.Q_m3_h,"s--",color=blue,label="Mapped")
    ax.set(title="Tunnel airflow",ylabel="Flow (m³/h)",xlabel="Steady window (ss_00…)")
    ax.legend(frameon=False)
    bx.axhline(0,color=ink,lw=1)
    for i,(e,c,l) in enumerate([(a.T_max_C-b.T_max_C,blue,"Flow substitution"),(b.peak_error_K,orange,"Remaining error")]):
        bx.bar(x+(i-.5)*.36,e,.36,color=c,label=l)
    bx.set(xticks=x,xticklabels=labels,xlabel="Steady window (ss_00…)",ylabel="Contribution to peak error (K)",title="Signed error decomposition")
    bx.legend(frameon=False)
    save(fig,OUT,"flow")
    fig,(ax,bx) = panels()
    ax.plot(labels,a[OBS["peak"]],"o-",color=ink,label="Rack measurement")
    bx.plot(labels,a.server_outlet_C,"o-",color=ink,label="Server measurement")
    for d,c,m,l in series:
        ax.plot(labels,d.T_max_C,marker=m,color=c,ls="--",label=l)
        bx.plot(labels,d.outlet_C,marker=m,color=c,ls="--",label=l)
    for panel,title in [(ax,"Peak CPU temperature"),(bx,"Outlet temperature diagnostic")]:
        panel.set(title=title,xlabel="Steady window (ss_00…)",ylabel="Temperature (°C)")
        panel.legend(frameon=False,loc="lower left")
    save(fig,OUT,"case4")


if __name__=="__main__":
    report()
