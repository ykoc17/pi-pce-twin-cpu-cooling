"""Vector and print-resolution figures for the setpoint migration."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from configs.data_config import INPUT_COLUMNS, PRESSURE, SETPOINT
from thermal_twin.airflow import evaluate
from thermal_twin.experimental import POWER, INLET, FAN, FLOW

COLORS = {1:"#00549f", 2:"#c45000", 3:"#00836d", 4:"#525252", 5:"#833e89"}
LABEL = {POWER:"Total CPU power (W)", INLET:"Inlet (°C)", SETPOINT:"S (fraction)",
         FAN:"F (raw)", FLOW:"Q (m³/h)"}


def scatter(ax, frame, x, y, dense=True):
    for k,g in frame.groupby("case_id"):
        ax.scatter(g[x], g[y], color=COLORS[k], label=f"Case {k}", marker="x" if k==4 else "o",
                   alpha=.45 if dense else .95, s=8 if dense else 27, linewidths=1 if k==4 else 0)
    ax.set_xlabel(LABEL[x])


@plt.rc_context({"pdf.fonttype":42,"font.size":9,"axes.spines.right":False,
                 "axes.spines.top":False,"axes.grid":True,"grid.color":"#e4e9ee","axes.axisbelow":True})
def figures(models, paired, folds, pressure, full, dev):
    from thermal_twin.setpoint import OUT
    def save(fig, name):
        for ext in ["pdf","png"]:
            fig.savefig(OUT/f"{name}.{ext}", dpi=320, bbox_inches="tight")
        plt.close(fig)

    fig, axes = plt.subplots(1,2,figsize=(8,4),layout="constrained",sharey=True)
    for ax, symbol, x in zip(axes, "SF", [SETPOINT,FAN]):
        scatter(ax,paired,x,FLOW)
        means = paired.groupby("case_id").mean(numeric_only=True)
        grid = np.linspace(paired[x].min(),paired[x].max(),300)
        spec = models[symbol]
        key = spec["selected"]
        ax.plot(grid,evaluate(key,spec["models"][key]["coefficients"],grid),color="#172b42",lw=1.5)
        ax.scatter(means[x],means[FLOW],marker="D",s=35,color="white",edgecolor="black",zorder=4)
        ax.set_title(f"Q({symbol})   /   "+key.replace("_"," "),loc="left")
    axes[0].set_ylabel("Venturi airflow (m³/h)")
    axes[1].legend(frameon=False,loc="lower right")
    save(fig,"airflow")
    fig, axes = plt.subplots(2,3,figsize=(9,5),sharey=True,layout="constrained")
    for row,symbol in enumerate("SF"):
        for ax,x in zip(axes[row],[SETPOINT if row==0 else FAN, POWER, INLET]):
            scatter(ax,paired,x,"error_"+symbol)
            ax.axhline(0,color="black",lw=.8)
        axes[row,0].set_ylabel(f"Q({symbol}) error (m³/h)")
    save(fig,"residuals")
    fig, ax = plt.subplots(figsize=(6,3),layout="constrained")
    for j,k in enumerate("SF"):
        sub=folds[(folds.input==k)&(folds.model==models[k]["selected"])]
        ax.bar(np.arange(4)+(j-.5)*.36,sub.RMSE,.36,color=["#00549f","#dd7700"][j],label=f"Q({k})")
    ax.set_xticks(range(4),["Case 1","Case 2","Case 3","Case 5"])
    ax.set(xlabel="Omitted development case",ylabel="RMSE (m³/h)",ylim=(0,6))
    ax.legend(ncol=2,frameon=False)
    save(fig,"validation")
    fig, axes = plt.subplots(1,3,figsize=(8.5,3.8),sharey=True,layout="constrained")
    for ax,x in zip(axes,[FLOW,SETPOINT,FAN]):
        scatter(ax,paired,x,PRESSURE)
        r=pressure[(pressure.input==x)&(pressure["sample"]=="fit")].iloc[0]
        grid=np.linspace(paired[x].min(),paired[x].max(),200)
        ax.plot(grid,r.a*grid+r.b*grid**2 if x==FLOW else r.a+r.b*grid,color="#172b42")
    axes[0].set_ylabel("SA3 measured differential (Pa)")
    axes[-1].legend(frameon=False,loc="lower right")
    save(fig,"pressure")
    fig, axes = plt.subplots(2,3,figsize=(8.5,5),layout="constrained")
    for ax,x in zip(axes[0],INPUT_COLUMNS):
        ax.hist([g[x] for _,g in full.groupby("case_id")],stacked=True,bins=10,color=list(COLORS.values()))
        ax.set_xlabel(LABEL[x])
    axes[0,0].set_ylabel("Window count")
    for ax,(x,y) in zip(axes[1],[(POWER,INLET),(POWER,SETPOINT),(INLET,SETPOINT)]):
        scatter(ax,full,x,y,False)
        ax.set_ylabel(LABEL[y])
    axes[1,2].legend(fontsize=7,frameon=False,loc="upper left")
    save(fig,"inputs")
