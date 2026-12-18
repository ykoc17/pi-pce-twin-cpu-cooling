"""Stage A training-only review figures, excluding independent test data."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from thermal_twin.pce_report import pair,save,COLORS
from thermal_twin.sequential_review import OUT,RULES,read


def build():
    limits = read(RULES)["limits"]
    q = pd.read_csv(OUT/"learning.csv")
    b = pd.read_csv(OUT/"best.csv")
    a = pd.read_csv(OUT/"candidates.csv")
    cost = read(OUT/"recommendation.json")["cost"]/60
    families = [("standard_pce","Standard",COLORS[0],"o"),("pi_pce","PI-PCE",COLORS[1],"x")]
    fig,(ax,bx) = pair()
    for family,label,c,m in families:
        d = b[b.family==family].sort_values("n_fit")
        ax.errorbar(d.n_fit,d.rmse_K,yerr=d.repeat_sd_K,marker=m,color=c,ms=8,
                    ls="--" if m=="x" else "-",label=label,capsize=3,mfc="white")
        for p,g in q[q.family==family].groupby("degree"):
            bx.plot(g.n_fit,g.rmse_K,marker=m,ms=8,mfc="white",color=COLORS[p-1],
                    ls="--" if m=="x" else "-",label=f"{label}, p={p}")
    for panel,title in [(ax,"Lowest CV error at each size"),(bx,"Fixed degree")]:
        panel.set(xticks=sorted(q.n_fit.unique()),xlabel="Rows used for fitting",ylabel="Out-of-fold RMSE (K)",title=title)
        panel.axhline(limits["rmse_K"],lw=.8,color="#555555",ls=":")
    ax.legend(frameon=False,loc="upper right")
    ax.set_ylim(0,1.15)
    bx.legend(frameon=False,fontsize=8,ncol=2,loc="upper right")
    bx.set_ylim(0,3.05)
    fig.supxlabel("Bars show one repeat SD. Dotted line is the RMSE limit. Coincident symbols indicate equal errors.",fontsize=10)
    save(fig,OUT,"learning")
    fig,(ax,bx) = pair()
    shared = q[q.family=="standard_pce"]
    for p,g in shared.groupby("degree"):
        ax.plot(g.n_fit,g.max_condition,marker="o",color=COLORS[p-1],label=f"Degree {p}")
    ax.legend(frameon=False)
    ax.set(xticks=sorted(q.n_fit.unique()),xlabel="Rows used for fitting",ylabel="Worst condition number",title="Both families   |   Limit 30")
    for family,label,c,m in families:
        g = a[a.family==family]
        bx.errorbar(g.degree,g.rmse_K,yerr=g.repeat_sd_K,marker=m,color=c,ms=9,
                    ls="--" if m=="x" else "-",label=label,capsize=3,mfc="white")
    bx.set(xticks=[1,2,3],xlabel="Total degree",ylabel="Out-of-fold RMSE (K)",title="Stage A   |   40 rows per fit")
    bx.legend(frameon=False)
    bx.axhline(limits["rmse_K"],ls=":",color="#555555")
    save(fig,OUT,"conditioning")
    fig,(ax,bx) = pair()
    values = []
    for family,label,c,m in families:
        t = pd.read_csv(OUT/(family+"_timing.csv"))
        values.append(t.evaluation_wall_s.iloc[0])
        g = a[a.family==family]
        ax.scatter(np.repeat(cost,len(g)),g.rmse_K,marker=m,color=c,s=90,label=label,
                   **({"facecolors":"none"} if m=="o" else {}))
    ax.set(xlabel="Shared CFD wall time (min)",ylabel="Out-of-fold RMSE (K)",
           xlim=(0,cost*1.35),title="One measured stage")
    ax.legend(frameon=False,loc="center left")
    for p,g in a.groupby("degree"):
        ax.text(cost+2,g.rmse_K.mean(),f"p={p}",va="center")
    bars = bx.bar(["Standard","PI-PCE"],values,color=[COLORS[0],COLORS[1]],width=.56)
    bx.bar_label(bars,fmt="%.3f s",padding=4)
    bx.set(ylim=(0,max(values)*1.22),ylabel="Elapsed time (s)",title="1,303 fits and scoring per family")
    fig.supxlabel("PI-PCE timing includes constraint and grid checks. No extra CFD cost is assigned to the second model.",fontsize=10)
    save(fig,OUT,"cost")
    fig,(ax,bx) = pair()
    loc = pd.read_csv(OUT/"locations.csv").sort_values("magnitude")
    img = ax.scatter(loc.P_W,loc.S_fraction,c=loc.magnitude,cmap="inferno_r",s=65)
    fig.colorbar(img,ax=ax,label="Positive slope (K/fraction)")
    ax.set(xlabel="Power (W)",ylabel="Setpoint",title="Standard quadratic reversals")
    bx.axis("off")
    g = a[a.degree==3].iloc[0]
    keys = ["rmse_K","mae_K","max_abs_K","under_K","repeat_sd_K","max_condition"]
    bx.axis("on")
    bx.barh(["RMSE","MAE","Max absolute","Underprediction","Repeat SD","Condition"],
            [g[k]/limits[k] for k in keys],color=COLORS[2])
    bx.invert_yaxis()
    bx.axvline(1,color=COLORS[1],ls="--")
    bx.set(title="Both cubics",xlabel="Fraction of approved upper limit",xlim=(0,1.05))
    fig.supxlabel("Left panel projects all inlet levels, showing the largest violation at each coordinate pair.",fontsize=10)
    save(fig,OUT,"checks")


if __name__=="__main__":
    build()
