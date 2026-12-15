"""M0 fields at native cell resolution and solver histories."""
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize
from matplotlib.ticker import MaxNLocator
import numpy as np

from thermal_twin.m0_report import read_value


def save(fig,out,name):
    for fmt in ("pdf","png"):
        fig.savefig(out/f"{name}.{fmt}",dpi=300,bbox_inches="tight")
    plt.close(fig)


def plot(geo,last,hist,out):
    ink = "#16334c"
    fig,axes = plt.subplots(3,1,figsize=(11,6.2),layout="constrained")
    fields = [
        ("Temperature (°C)", "inferno", {r:read_value(last/r/"T")-273.15 for r in geo}),
        ("Air speed (m/s)", "viridis", {"Air":np.linalg.norm(read_value(last/"Air/U",vector=True),axis=1)}),
        ("Static gauge pressure (Pa)", "coolwarm", {"Air":read_value(last/"Air/p")}),
    ]
    for ax,(title,cmap,values) in zip(axes,fields):
        data = np.concatenate(list(values.values()))
        norm = Normalize(data.min(),data.max())
        for r,v in values.items():
            polys = PolyCollection(geo[r][0]*1000,array=v,norm=norm,cmap=cmap,
                                   edgecolors="none",rasterized=True)
            ax.add_collection(polys)
        ax.set(xlim=(0,508),ylim=(0,40),ylabel="y (mm)",yticks=[0,20,40],facecolor="#c5cbd0")
        ax.set_title(title,loc="left",color=ink,weight="bold",fontsize=12)
        ax.set_title("Flow →",loc="right",color=ink,fontsize=10)
        fig.colorbar(polys,ax=ax,pad=.015,ticks=MaxNLocator(4))
    axes[-1].set_xlabel("x (mm)     •     Vertical scale enlarged")
    save(fig,out,"fields")

    fig,(ax,bx) = plt.subplots(2,1,figsize=(10,5.8),sharex=True,layout="constrained")
    for cpu,color in zip(("CPU1","CPU2"),("#026a93","#c34a17")):
        ax.plot(hist.iteration,hist[cpu+"_max_C"],color=color,label=cpu+" peak")
        ax.plot(hist.iteration,hist[cpu+"_volAverage_C"],color=color,ls="--",label=cpu+" mean")
    for field in ("Ux","Uy","k","omega","h","p_rgh"):
        bx.semilogy(hist.iteration,hist[field+"_initial"].replace(0,np.nan),lw=1,label=field)
    ax.set_ylabel("Temperature (°C)")
    bx.set_ylabel("Initial residual")
    bx.set_xlabel("SIMPLE iteration")
    for panel,title in [(ax,"Solid cell temperatures"),(bx,"Equation residuals")]:
        panel.set_title(title,loc="left",color=ink,weight="bold")
        panel.grid(alpha=.18)
        panel.legend(loc="upper left",bbox_to_anchor=(1,1),frameon=False)
        panel.margins(x=0)
    save(fig,out,"convergence")
