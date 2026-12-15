"""Plot audited values only, with the two socket peaks shown separately."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from thermal_twin.verification import OUT, WINDOWS

COLORS = ("#006c85","#bc4a23")
INK = "#143654"


def save(fig,stem):
    for ax in fig.axes:
        ax.spines[["top","right"]].set_visible(False)
        ax.grid(axis="y",alpha=.18)
        ax.set_axisbelow(True)
    for fmt in ("png","pdf"):
        fig.savefig(OUT/f"{stem}.{fmt}",dpi=300,bbox_inches="tight")
    plt.close(fig)


def plots():
    mesh = pd.read_csv(OUT/"mesh.csv")
    fig,axes = plt.subplots(2,2,figsize=(10,5.8),layout="constrained",sharex=True)
    for i,sid in enumerate(WINDOWS):
        m = mesh.loc[mesh.window==sid]
        for j in (1,2):
            axes[0,i].plot(m.mesh,m[f"CPU{j}_max_C"]-m.T_inlet_C,"o-",color=COLORS[j-1],label=f"CPU {j}")
        axes[0,i].set_title(f"{sid}   •   {m.P_W.iloc[0]:.0f} W",weight="bold",color=INK,loc="left")
        axes[0,i].legend(frameon=False,ncol=2,loc="center left")
        axes[1,i].plot(m.mesh,m.dp_Pa,"o-",color=INK)
        axes[1,i].ticklabel_format(axis="y",useOffset=False)
        for ax in axes[:,i]:
            ax.margins(x=.12,y=.15)
    axes[0,0].set_ylabel("Peak rise (K)")
    axes[1,0].set_ylabel("Pressure drop (Pa)")
    save(fig,"mesh")

    df = pd.read_csv(OUT/"sensitivity.csv")
    fig,(a,b) = plt.subplots(1,2,figsize=(10,5.7),layout="constrained",width_ratios=[1.15,1])
    y = np.arange(len(df))
    labels = {"split_check":"Saved flow", "reference":"Fresh staged solve",
              "warm":"Half initial speed","relax":"Velocity relaxation 0.55",
              "tight":"Tighter tolerances","short":"400 steps","extended":"1,600 steps",
              "linearUpwind":"Momentum linear upwind (C)",
              "medium_linearUpwind":"Momentum linear upwind (M)",
              "thermal_scheme":"Limited heat (C)","medium_thermal_scheme":"Limited heat (M)",
              "coarse_blend":"Blended heat (C)","medium_blend":"Blended heat (M)"}
    for j,r in df.iterrows():
        if r.accepted:
            a.scatter(max(abs(r.delta_peak_K),1e-9),j,c=COLORS[0],s=55)
        else:
            a.text(3e-9,j,"Failed checks",va="center",color=COLORS[1],fontsize=9)
    a.set_yticks(y,[labels[k] for k in df.run],fontsize=9)
    a.set_ylim(len(df)-.4,-.6)
    a.set_xscale("log")
    a.axvline(1,color=INK,ls="--")
    a.set_xlabel("Absolute peak change (K) • dashed line at 1 K",fontsize=9)
    a.set_title("Solver settings",color=INK,weight="bold",loc="left")
    p = pd.read_csv(OUT/"perturbations.csv")
    for j,sid in enumerate(WINDOWS):
        rows = p[p.window==sid]
        x = np.arange(3)+(j-.5)*.37
        bars = b.bar(x,rows.delta_K,width=.36,label=sid,color=COLORS[j])
        b.bar_label(bars,fmt="%.2f",padding=3,fontsize=9)
    b.axhline(0,color=INK,lw=.7)
    b.set_xticks(np.arange(3),["P\n+10%","Inlet\n+3 K","S\n+0.01 / +0.03"])
    b.set_ylabel("Signed peak change (K)")
    b.set_title("One input at a time",color=INK,weight="bold",loc="left")
    b.legend(frameon=False,loc="upper right")
    b.margins(y=.2)
    save(fig,"sensitivity")

    df = pd.read_csv(OUT/"costs.csv")
    fig,(a,b) = plt.subplots(1,2,figsize=(10,5.7),layout="constrained")
    a.plot(df.workers,df.workers,"--",label="Ideal",color="#888888")
    a.plot(df.workers,df.speedup,"o-",label="Measured",color=COLORS[0])
    a.set(xlabel="Concurrent jobs",ylabel="Throughput / serial throughput",xticks=df.workers)
    a.legend(frameon=False)
    a.set_title("Coarse mesh speed-up",color=INK,weight="bold",loc="left")
    sizes = [50,75,100,150]
    for j,row in df.iterrows():
        b.plot(sizes,[row[f"train{n}_test50_h"] for n in sizes],"o-",label=f"{int(row.workers)} concurrent",
               color=(*COLORS,INK)[j])
    b.set(xlabel="Training points (+50 independent tests)",ylabel="Estimated wall time (h)",xticks=sizes)
    b.set_title("Cost at measured throughput",color=INK,weight="bold",loc="left")
    b.legend(frameon=False)
    save(fig,"benchmark")


if __name__=="__main__":
    plots()
