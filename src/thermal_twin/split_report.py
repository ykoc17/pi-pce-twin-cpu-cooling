"""Descriptive CFD comparison. Signed errors always mean prediction minus observation."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from thermal_twin import cfd, m0_report, verification as v
from thermal_twin.m0_plots import save
from thermal_twin.power_split import observations, OUT, CONFIG, P,T,S, setpoint
from thermal_twin.split_study import PAIRS, MODELS

COLORS = ["#47627c","#c1752a","#00837c","#805a99"]
LABELS = ["M1 equal","M2 constant","M3 linear","Measured split"]


def comparison():
    d,_ = observations()
    rows = []
    for sid,level in PAIRS:
        obs = d.loc[sid]
        if obs.classification!="no apparent":
            raise ValueError(f"{sid} outside study screen")
        for model in MODELS:
            bundle = v.load(OUT/"runs"/f"{sid}_{level}_{model}.json")
            rec,m = bundle["run"],bundle["summary"]
            job = rec["job"]
            cfg = job["configuration"].copy()
            cfg.pop("split",None)
            if (rec["status"]!="success" or not all(rec["quality"].values()) or
                job["variant"]!=model or job["inputs"]!=v.operating(sid) or
                cfg!=cfd.configuration("M1",level) or rec["partition"]!="development"):
                raise ValueError("Unmatched CFD simulation")
            m0_report.check_balance(m)
            powers = m["integrated_sources_W"]
            np.testing.assert_allclose(sum(powers.values()),obs[P]/9,rtol=1e-10)
            a = powers["CPU1"]*9/obs[P]
            temp = m["temperatures"]
            t1,t2 = temp["CPU1_max_C"],temp["CPU2_max_C"]
            peak = max(t1,t2)
            result = m["results"]
            row = dict(observation_id=sid,case_id=obs.case_id,mesh=level,variant=model,
                       diagnostic=model=="measured_split",P_W=obs[P],T_inlet_C=obs[T],S_fraction=obs[S],
                       Q_m3_h=job["inputs"]["Q_m3_h"],alpha=a,observed_alpha=obs.alpha,
                       cpu1_W=powers["CPU1"],cpu2_W=powers["CPU2"],**temp,
                       measured_cpu1_C=obs.cpu1_temp_C,measured_cpu2_C=obs.cpu2_temp_C,
                       measured_rack_C=obs[setpoint.TARGET_COLUMN],measured_gap_K=obs.gap_C,
                       gap_K=t2-t1,error_gap_K=t2-t1-obs.gap_C,
                       error_CPU1_K=t1-obs.cpu1_temp_C,error_CPU2_K=t2-obs.cpu2_temp_C,
                       error_position_max_K=peak-obs.position_max_C,
                       error_rack_max_K=peak-obs[setpoint.TARGET_COLUMN],
                       dp_Pa=result["dp_Pa"],outlet_C=result["outlet_C"],
                       energy_error_fraction=result["energy_error_fraction"],
                       mass_error_fraction=result["mass_error_fraction"],
                       region_error_W=max(map(abs,m["regional_imbalance_W"].values())),
                       residual=m["last100_residual"],runtime_s=m["solver_wall_s"],run_id=rec["run_id"])
            if model=="M1":
                baseline = row.copy()
            np.testing.assert_allclose(row["dp_Pa"],baseline["dp_Pa"],rtol=1e-9)
            for k in ("CPU1_max_C","CPU2_max_C","T_max_C","gap_K"):
                row["delta_"+k] = row[k]-baseline[k]
                row[k+"_per_pct_point"] = row["delta_"+k]/(100*(a-.5)) if model!="M1" else np.nan
            rows.append(row)
    data = pd.DataFrame(rows)
    data.to_csv(OUT/"comparison.csv",index=False,float_format="%.11g")
    coarse = data[data.mesh=="coarse"]
    keys = [k for k in data if k.startswith("error_")]
    coarse.groupby("variant")[keys].agg(["mean",lambda x:x.abs().mean(),
                                         lambda x:np.sqrt(np.mean(x*x))]).rename(
        columns={"mean":"bias","<lambda_0>":"MAE","<lambda_1>":"RMSE"}).to_csv(OUT/"temperature_errors.csv")
    return coarse


def setup():
    fig,axes = plt.subplots(1,2,figsize=(10.5,5.25),layout="constrained")
    for ax in axes:
        ax.spines[["top","right"]].set_visible(False)
        ax.tick_params(length=3,labelsize=11)
        ax.set_axisbelow(True)
        ax.grid(axis="y",color="#dce4ea",lw=.8)
    return fig,axes


def evidence():
    d,pairs = observations()
    params = v.load(CONFIG)
    fig,(ax,bx) = setup()
    for label,marker,color in zip(("no apparent","suspected","strong"),("o","^","X"),(COLORS[2],COLORS[1],"#ad4346")):
        subset = d[d.classification==label]
        ax.scatter(subset[P],100*subset.alpha,label=label.capitalize(),marker=marker,color=color,s=65,edgecolor="white",lw=.6,zorder=3)
    x = np.array(params["range_W"])
    ax.plot(x,100*(params["M3"]["offset"]+params["M3"]["per_W"]*x),color=COLORS[2])
    ax.axhline(50,color=COLORS[0],ls="--",lw=1)
    ax.set(xlabel="Total CPU power (W)",ylabel="CPU1 power share (%)",ylim=(47,65))
    ax.set_title("Throttling screen",loc="left",weight="bold",fontsize=15)
    ax.legend(frameon=False,loc="upper left",title="Evidence",fontsize=11)
    clean = d[d.classification=="no apparent"].sort_values(P)
    for i,(sid,row) in enumerate(clean.iterrows()):
        y = pairs.loc[pairs.observation_id==sid,"alpha"]*100
        bx.scatter(np.full(len(y),i),y,color="#9bafbe",s=25,label="Individual servers" if i==0 else None)
        bx.scatter(i,row.alpha*100,color=COLORS[2],marker="D",s=46,label="Weighted share" if i==0 else None)
    bx.axhline(50,color=COLORS[0],ls="--",lw=1)
    bx.set_xticks(range(len(clean)),[f"{i:.0f}" for i in clean[P]],rotation=50)
    bx.set(xlabel="Total CPU power by window (W)",ylabel="CPU1 power share (%)",ylim=(44,61))
    bx.set_title("Screen-negative windows",loc="left",weight="bold",fontsize=15)
    bx.legend(frameon=False,fontsize=11)
    save(fig,OUT,"shares")
    scores = pd.read_csv(OUT/"scores.csv").query("sample=='primary'")
    fig,(ax,bx) = setup()
    for i,(_,r) in enumerate(scores.iterrows()):
        ax.bar(np.arange(4)+.24*(i-1),[r[f"error_W_case{c}_rmse"] for c in (1,2,3,5)],
               width=.22,color=COLORS[i],label=LABELS[i])
    ax.set_xticks(range(4),["Case 1","Case 2","Case 3","Case 5"])
    ax.set_title("Omitted case",loc="left",weight="bold",fontsize=15)
    ax.legend(frameon=False,fontsize=11)
    ax.set_ylabel("Socket power RMSE (W)")
    bars = bx.bar(["Equal","Constant","Linear"],scores.error_W_mean_case_rmse,color=COLORS[:3],width=.6)
    bx.bar_label(bars,fmt="%.3f W",padding=4,fontsize=12)
    bx.set_ylim(0,1.3)
    bx.set_ylabel("Mean socket RMSE (W)")
    bx.set_title("Equal weight per case",loc="left",weight="bold",fontsize=15)
    save(fig,OUT,"folds")


def effects(coarse):
    fig,(ax,bx) = setup()
    for j,(key,label) in enumerate([("error_rack_max_K","Error against rack peak (K)"),
                                    ("error_gap_K","Error in CPU2 − CPU1 (K)")]):
        panel = (ax,bx)[j]
        panel.axhline(0,color="#203143",lw=1)
        for i,k in enumerate(MODELS):
            sub = coarse[coarse.variant==k].sort_values("P_W")
            panel.bar(np.arange(3)+.19*(i-1.5),sub[key],width=.175,label=LABELS[i],color=COLORS[i])
        panel.set_xticks(range(3),[f"{p:,.0f} W" for p in sub.P_W])
        panel.set_title(label,loc="left",weight="bold",fontsize=14)
        panel.set_xlabel("Total CPU power",fontsize=12)
    ax.legend(frameon=False,loc="lower left",fontsize=10)
    fig.supxlabel("Coarse mesh    /    Prediction minus measurement    /    Measured split is diagnostic only",fontsize=11)
    save(fig,OUT,"errors")

    fig,(ax,bx) = setup()
    for j,(key,label) in enumerate([("delta_T_max_C","Peak shift from M1 (K)"),
                                    ("delta_gap_K","Gap shift from M1 (K)")]):
        panel = (ax,bx)[j]
        panel.axhline(0,color="#203143",lw=1)
        for i,k in enumerate(MODELS[1:]):
            sub = coarse[coarse.variant==k].sort_values("P_W")
            panel.bar(np.arange(3)+.23*(i-1),sub[key],width=.21,label=LABELS[i+1],color=COLORS[i+1])
        panel.set_xticks(range(3),[f"{p:,.0f} W" for p in sub.P_W])
        panel.set_title(label,loc="left",weight="bold",fontsize=14)
        panel.set_xlabel("Total CPU power",fontsize=12)
        panel.margins(y=.18)
    handles,labels = ax.get_legend_handles_labels()
    fig.legend(handles,labels,ncols=3,loc="outside lower center",frameon=False,fontsize=12)
    save(fig,OUT,"shifts")


if __name__=="__main__":
    evidence()
    effects(comparison())
