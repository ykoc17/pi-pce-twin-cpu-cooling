"""Planar CAD partition and local grid from exported mesh coordinates."""
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np

from thermal_twin.mesh import layout, REGIONS
from thermal_twin.mesh_checks import array


def figures(root, cfg, levels, output):
    colors = {"Air":"#dcf1fa", "CPU":"#ff9954", "SinkBase":"#465b79", "FinZone":"#a6dfd1"}
    ink = "#193653"

    def panel(ax, xlim, ylim):
        for name,(x,y,u,v) in layout(cfg).items():
            kind = name.rstrip("12")
            ax.add_patch(Rectangle((x,y),u-x,v-y,facecolor=colors[kind],
                                   edgecolor=ink,hatch="//" if kind=="FinZone" else None))
        ax.set(xlim=xlim,ylim=ylim,aspect="equal",xlabel="x (mm)")
        ax.tick_params(labelsize=9)

    def save(fig,stem):
        for ext in ("pdf","png"):
            fig.savefig(output/f"{stem}.{ext}",dpi=300,bbox_inches="tight")
        plt.close(fig)

    fig,(full,detail) = plt.subplots(2,1,figsize=(10,5.6),height_ratios=[1,3],layout="constrained")
    panel(full,(0,508),(0,40))
    full.set_title("One server   •   Longitudinal section",loc="left",color=ink,weight="bold")
    full.text(9,17,"Inlet  →",color=ink)
    full.text(499,17,"→  Outlet",ha="right",color=ink)
    panel(detail,(185,295),(0,40))
    detail.text(240,20,"Fin zone 1\nAir cells",ha="center",va="center",
                bbox=dict(facecolor="white",edgecolor="none",pad=4))
    detail.text(240,6,"Heat sink base 1",color="white",ha="center",va="center")
    detail.text(240,2,"CPU 1",ha="center",va="center")
    for ax in (full,detail):
        ax.set_ylabel("y (mm)")
    save(fig,"geometry")

    fig,axes = plt.subplots(1,len(levels),figsize=(10,5.2),layout="constrained",squeeze=False)
    fig.suptitle("CPU 1   •   Upstream edge and base contact",color=ink,weight="bold")
    for i,(level,result) in enumerate(levels.items()):
        ax = axes[0,i]
        panel(ax,(213,222),(0,10))
        if i==0:
            ax.set_ylabel("y (mm)")
        # All blocks share the same Cartesian cuts along each axis.
        for region in REGIONS:
            pts = array(root/level/"constant"/region/"polyMesh/points",3,float)*1000
            xy = pts[(pts[:,2]==0)&(pts[:,0]>=212)&(pts[:,0]<=223)&(pts[:,1]<=11),:2]
            if not len(xy):
                continue
            y = np.unique(xy[:,1])
            # Clip grid lines at the actual occupied cells, including the air recess.
            for a,b in zip(y,y[1:]):
                xs = np.intersect1d(xy[xy[:,1]==a,0],xy[xy[:,1]==b,0])
                if len(xs)>1:
                    ax.vlines(xs,a,b,color=ink,lw=.34)
                    ax.hlines([a,b],xs.min(),xs.max(),color=ink,lw=.34)
        ax.set_title(f"{level.capitalize()}\n{result['total_cells']:,} cells",color=ink)
    save(fig,"refinement")
