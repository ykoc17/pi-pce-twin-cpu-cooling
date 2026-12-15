"""Verify downstream transport and illustrate local flow direction in the accepted case."""
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import TwoSlopeNorm
import numpy as np

from extend_relationships import ROOT, build
from thermal_twin.m0_report import array, geometry, read_value


def check(case, output):
    summary = json.loads((output/"summary.json").read_text())
    assert json.loads((case/"inputs.json").read_text())["inputs"] == summary["inputs"]
    air = case/str(summary["config"]["iterations"])/"Air"
    mesh = case/"constant/Air/polyMesh"
    flux = read_value(air/"phi")
    faces = array(mesh/"faces",5,np.int32)[:len(flux),1:]
    q = array(mesh/"points",3,float)[faces]
    normals = np.cross(q[:,1]-q[:,0],q[:,3]-q[:,0])
    mask = abs(normals[:,0])>1e-10
    x,index = np.unique(q[mask,0,0].round(10),return_inverse=True)
    through = np.bincount(index,weights=flux[mask]*np.sign(normals[mask,0]))
    inlet = read_value(air/"phi","inlet")
    outlet = read_value(air/"phi","outlet")
    assert len(inlet)==len(outlet)==52 and np.all(inlet<0) and np.all(outlet>0)
    assert len(x)==465 and np.allclose(through,-inlet.sum(),atol=0,rtol=1e-8)
    assert np.isclose(outlet.sum(),-inlet.sum(),atol=0,rtol=1e-8)
    xy,_ = geometry(case,"Air")
    ux = read_value(air/"U",vector=True)[:,0]
    print("Net kg/s",through.min(),through.max(),"Negative Ux cells",sum(ux<0))
    fig,axes = plt.subplots(2,1,figsize=(10,5.6),layout="constrained")
    for ax,limits,title in zip(axes,[(0,508,0,40),(175,325,0,16)],
                               ["Whole passage   •   Flow from left to right","Detail   •   First CPU and base"]):
        field = PolyCollection(xy*1000,array=ux,cmap="RdBu",norm=TwoSlopeNorm(0,-.3,1.8),
                               edgecolors="none",rasterized=True)
        ax.add_collection(field)
        ax.axis(limits)
        ax.set(xlabel="x (mm)",ylabel="y (mm)",facecolor="#acb3bc")
        ax.set_title(title,loc="left",weight="bold",color="#16334c")
    fig.colorbar(field,ax=axes,orientation="horizontal",ticks=[-.3,0,.3,.6,.9,1.2,1.5,1.8],
                 label="Streamwise velocity (m/s)",aspect=48,pad=.03)
    fig.savefig(output/"direction.pdf",dpi=300)
    fig.savefig(output/"direction.png",dpi=240)
    plt.close(fig)


if __name__=="__main__":
    path = ROOT/"results/M0"
    check(Path(sys.argv[1]),path)
    build([("11e","M0  |  Downstream flow and local recirculation","direction",[
        ("Open boundaries","All 52 inlet faces carry air in.","All 52 outlet faces carry air out."),
        ("Inside the passage","All 465 internal sections carry","8.582 g/s downstream, including","the sections beside the bases."),
        ("Local reversal","Red shows negative x velocity.","The minimum is -0.252 m/s.","Grey denotes the solids.")],
        "Vertical scale enlarged. The direction check uses signed mass flux through the faces of the coarse grid.")],
        path,"Stage II model M0",before="Thanks for listening!")
