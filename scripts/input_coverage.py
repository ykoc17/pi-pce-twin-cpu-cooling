"""Reproduce the Section 8.1 projections from input coordinates alone."""
from pathlib import Path
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.spatial import ConvexHull, Delaunay

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/27_input_coverage"
DESIGN = ROOT / "data/synthetic/M1-v1-sequential"
RELEASE = ROOT / "models/M1-A-cubic-v1"
X = ["P_W", "T_inlet_C", "S_fraction"]
PAIRS = [(0, 1), (0, 2), (1, 2)]


def assess():
    train = pd.read_csv(DESIGN/"train.csv").iloc[:50].copy()
    test = pd.read_csv(DESIGN/"test.csv")
    for frame, path in [(train, RELEASE/"train.csv"), (test, DESIGN/"releases/M1-A-cubic-v1/test.csv")]:
        released = pd.read_csv(path, usecols=["sample_id", *X]).set_index("sample_id")
        assert len(frame) == len(released) == 50
        np.testing.assert_allclose(frame[X], released.loc[frame.sample_id, X], rtol=1e-10)
    exp = pd.read_csv(ROOT/"results/22_experimental_validation/M1-A-cubic-v1/all-cases/windows.csv",
                      usecols=["observation_id", "case_id", "partition", *X],
                      converters={"S_fraction": float}).rename(columns={"observation_id":"sample_id"})
    assert exp.case_id.eq(4).equals(exp.partition.eq("holdout"))
    data = pd.concat([train.assign(partition="train"), test.assign(partition="test"), exp],
                     ignore_index=True)
    assert data.sample_id.is_unique and not data.iloc[:100].duplicated(X).any()
    bounds = np.array(json.loads((RELEASE/"standard_pce.json").read_text())["bounds"])
    z = (data[X].values-bounds[:,0])/np.ptp(bounds,axis=1)
    assert np.all((z>=-1e-10)&(z<=1+1e-10))
    dev = z[data.partition.eq("development")]
    assert len(dev)==15 and len(exp)==19
    hull = ConvexHull(dev)
    data["inside_3D"] = np.max(z@hull.equations[:,:3].T+hull.equations[:,3],axis=1)<=1e-10
    np.testing.assert_array_equal(data.inside_3D, Delaunay(dev).find_simplex(z,tol=1e-10)>=0)
    np.testing.assert_array_equal(data.inside_3D.iloc[:50],pd.read_csv(
        RELEASE/"train.csv",usecols=["inside_dev_hull"]).inside_dev_hull)
    projections = []
    for i,j in PAIRS:
        name = "inside_"+"PTS"[i]+"PTS"[j]
        projections.append(name)
        data[name] = Delaunay(dev[:,[i,j]]).find_simplex(z[:,[i,j]],tol=1e-10)>=0
    data["inside_all_projections"] = data[projections].all(axis=1)
    assert data.loc[data.inside_3D, "inside_all_projections"].all()
    data["misleading_in_all_three"] = data.inside_all_projections & ~data.inside_3D
    return data, hull.volume


def plot(data):
    fig, axes = plt.subplots(1,3,figsize=(12,5.17))
    fig.subplots_adjust(left=.058,right=.988,bottom=.275,top=.96,wspace=.31)
    names = ["CPU power (W)", "Inlet temperature (°C)", "Fan setpoint (fraction)"]
    dev = data.loc[data.partition.eq("development"),X].values
    for ax,(i,j) in zip(axes,PAIRS):
        poly = dev[ConvexHull(dev[:,[i,j]]).vertices]
        ax.fill(poly[:,i],poly[:,j],facecolor="#e2ece7",edgecolor="#73988a",
                label="Development hull (projected)",zorder=0)
        for group, marker, color in [("train","o","#135dab"),("test","^","#c2510a")]:
            for inside in [True,False]:
                g = data[data.partition.eq(group)&data.inside_3D.eq(inside)]
                ax.scatter(g[X[i]],g[X[j]],marker=marker,s=40 if inside else 26,
                           facecolor=color if inside else "none",edgecolor=color,
                           linewidth=1.25,zorder=3 if inside else 2,
                           label=f"{group.title()} · {'inside' if inside else 'outside'} ({len(g)})")
        for group,marker,color,label in [("development","s","#152533","Development (15)"),
                                          ("holdout","*","#a40064","Case 4 (4)")]:
            g=data[data.partition.eq(group)]
            ax.scatter(g[X[i]],g[X[j]],marker=marker,s=59 if marker=="s" else 155,
                       facecolor=color,edgecolor="white",linewidth=.75,label=label,zorder=4)
        ax.set(xlabel=names[i],ylabel=names[j])
        ax.spines[["top","right"]].set_visible(False)
        ax.tick_params(labelsize=11)
        ax.xaxis.label.set_size(12)
        ax.yaxis.label.set_size(12)
        ax.margins(.065)
    handles,labels=axes[0].get_legend_handles_labels()
    for order,y in [([1,2,3,4],.078),([5,6,0],.002)]:
        fig.legend([handles[k] for k in order],[labels[k] for k in order],
                   ncols=len(order),frameon=False,loc="lower center",bbox_to_anchor=(.5,y),
                   fontsize=12,handletextpad=.3,columnspacing=1.55)
    for ext in ["pdf","png"]:
        fig.savefig(OUT/f"coverage.{ext}",dpi=320)


if __name__=="__main__":
    data, fraction = assess()
    OUT.mkdir(exist_ok=True)
    data.to_csv(OUT/"membership.csv",index=False)
    counts = data.groupby("partition").agg(n=("sample_id","size"),inside=("inside_3D","sum"),
                       projected_only=("misleading_in_all_three","sum"))
    counts["outside"] = counts.n-counts.inside
    counts.to_csv(OUT/"counts.csv")
    (OUT/"volume.json").write_text(json.dumps({"normalized_hull_volume":fraction},indent=2)+"\n")
    print(fraction,counts)
    plot(data)
