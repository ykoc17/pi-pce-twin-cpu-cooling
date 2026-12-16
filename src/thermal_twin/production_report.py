"""Stage-level descriptive outputs. No regression, test labels or surrogate fitting."""
import sys
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from thermal_twin.production_release import read_release,ROOT,OUT,cfd,gate,report
from thermal_twin.m0_plots import save

BLUE,TEAL,ORANGE,INK = report.BLUE,report.TEAL,report.ORANGE,report.INK


def size(folder):
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())


def statistics(stage,frame):
    root = ROOT/stage
    timings = gate.load(root/"batches.json")
    files = sorted(root.glob("*-*.csv"))
    logs = pd.concat([pd.read_csv(p) for p in files])
    production_s = sum(r["elapsed_s"] for r in timings)
    pilot_s = gate.load(root/"timing.json")["elapsed_s"]
    cases = {cfd.ROOT/"train"/r.config_hash/r.run_id for r in frame.itertuples()}
    flows = {cfd.ROOT/"train/flows"/k for k in frame.flow_id}
    q = frame
    return dict(stage=stage,n=len(frame),pilots=int(frame.pilot.sum()),new=int((~frame.pilot).sum()),
                failed_attempts=len(gate.load(root/"failed_attempts.json")),
                valid=int(q.numerically_valid.sum()),invalid=int((~q.numerically_valid).sum()),
                primary_status_counts=q.status.value_counts().to_dict(),
                thermal_limit_C=None,thermal_exceedances=None,
                limit_unclassified=int(q.thermal_limit_exceeded.isna().sum()),
                workers=sorted(set(r["workers"] for r in timings)),
                production_s=production_s,pilot_s=pilot_s,total_wall_s=production_s+pilot_s,
                mean_s=q.runtime_s.mean(),max_s=q.runtime_s.max(),min_s=q.runtime_s.min(),
                new_mean_s=q.loc[~q.pilot,"runtime_s"].mean(),new_max_s=q.loc[~q.pilot,"runtime_s"].max(),
                minimum_free_disk_GiB=logs.free_disk_GiB.min(),minimum_available_MiB=int(logs.available_MiB.min()),
                peak_1min_load=logs.load_1min.max(),
                portable_bytes=size(root),case_bytes=sum(map(size,cases)),flow_bytes=sum(map(size,flows)),
                max_abs={k:float(q[k].abs().max()) for k in
                         ["source_error_W","energy_error_fraction","mass_error_fraction",
                          "max_residual_100","max_span_100_K","max_region_imbalance_W",
                          "max_interface_error_W","dp_drift_Pa","outlet_drift_K"]},
                support={k:int(q[k].sum()) for k in ["inside_dev_hull","inside_calibration_hull","in_fan_band"]},
                cpu2_hotter=int((q.CPU2_max_C>q.CPU1_max_C).sum()),
                hottest=q.loc[q.T_max_C.idxmax(),"sample_id"],coolest=q.loc[q.T_max_C.idxmin(),"sample_id"])


def plots(d,dest):
    def pair():
        fig,axes = plt.subplots(1,2,figsize=(10.5,5.0),layout="constrained")
        for ax in axes:
            ax.set_axisbelow(True)
            ax.grid(axis="y",color="#dce4ea")
            ax.spines[["top","right"]].set_visible(False)
            ax.tick_params(labelsize=11)
        return fig,axes
    fig,axes = pair()
    for ax,y,title in zip(axes,("T_max_C","peak_rise_K"),("Maximum CPU temperature (°C)","Peak rise above inlet (K)")):
        dots = ax.scatter(d.P_W,d[y],c=d.S_fraction,cmap="viridis",edgecolors=INK,lw=.5,s=50)
        ax.set(xlabel="Total CPU power (W)",ylabel=title)
    fig.colorbar(dots,ax=axes,label="Fan setpoint fraction")
    save(fig,dest,"response")
    fig,(ax,bx) = pair()
    for k,color,label in [("CPU1",BLUE,"CPU1"),("CPU2",TEAL,"CPU2")]:
        ax.scatter(d.S_fraction,(d[k+"_max_C"]-d.T_inlet_C)/d[k+"_W"],color=color,s=25,label=label)
    ax.legend(frameon=False)
    ax.set(xlabel="Fan setpoint fraction",ylabel="Position rise / socket power (K/W)")
    bx.scatter(d.Q_predicted_m3_h,d.dp_Pa,color=BLUE,s=28)
    bx.set(xlabel="Tunnel airflow (m³/h)",ylabel="Passage pressure drop (Pa)")
    save(fig,dest,"cooling")
    fig,(ax,bx) = pair()
    for name,color,label in [("mass_error_fraction",TEAL,"Mass"),("energy_error_fraction",ORANGE,"Energy")]:
        ax.scatter(d.sequence_index,d[name].abs(),s=21,label=label,color=color)
    ax.set(yscale="log",ylabel="Absolute imbalance fraction",xlabel="Training sequence index")
    ax.legend(frameon=False)
    for pilot,color,label in [(False,BLUE,"New"),(True,ORANGE,"Reused pilot")]:
        b = d[d.pilot==pilot]
        bx.scatter(b.sequence_index,b.runtime_s,s=30,label=label,color=color)
    bx.set(xlabel="Training sequence index",ylabel="Individual runtime (s)")
    bx.legend(frameon=False)
    save(fig,dest,"quality")


def build(stage):
    d = read_release(stage)
    dest = OUT/stage
    dest.mkdir(exist_ok=True,parents=True)
    stats = statistics(stage,d)
    cfd.save(dest/"summary.json",stats)
    d[["P_W","T_inlet_C","S_fraction","Q_predicted_m3_h","u_inlet_m_s","CPU1_max_C",
       "CPU2_max_C","T_max_C","peak_rise_K","outlet_C","delta_p_CFD_Pa","runtime_s"]].describe().T.to_csv(dest/"ranges.csv")
    coverage = report.s.quality(report.unit(d[report.COLS].values))
    cfd.save(dest/"coverage.json",{k:v.item() if isinstance(v,np.generic) else v for k,v in coverage.items()})
    plots(d,dest)


if __name__=="__main__":
    build(sys.argv[1])
