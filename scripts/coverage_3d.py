"""Section 8.1. Plot the full experimental hull and unchanged sample coordinates."""
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch
from mpl_toolkits.mplot3d import proj3d
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from scipy.spatial import ConvexHull
from scipy.spatial.distance import pdist

from input_coverage import OUT, X, assess


def main():
    data, volume = assess()
    xyz = data[X].to_numpy()
    dev = xyz[data.partition == "development"]
    hull = ConvexHull(dev)
    fig = plt.figure(figsize=(10, 5.35))
    ax = fig.add_axes([.02,.105,.62,.9], projection="3d", computed_zorder=False)
    ax.set_proj_type("ortho")
    ax.set_box_aspect((1.45,1.08,1),zoom=1.03)
    ax.set(xlim=(350,1820),ylim=(24.5,45.5),zlim=(.425,.915),
           xticks=[400,800,1200,1600],yticks=[25,30,35,40,45],zticks=[.45,.55,.65,.75,.85])
    ax.set_xlabel("CPU power (W)",labelpad=9,fontsize=12)
    ax.set_ylabel("Inlet temperature (°C)",labelpad=9,fontsize=12)
    ax.set_zlabel("Fan setpoint (fraction)",labelpad=9,fontsize=12)
    # Choose only the viewing angle. Penalize projected overlaps, especially for filled markers.
    def score(angle):
        ax.view_init(*angle)
        u,v,_ = proj3d.proj_transform(*xyz.T,ax.get_proj())
        dist = pdist(np.column_stack([u,v]))
        return np.minimum(dist/.005,1).sum()
    angle = max(((el,az) for el in range(16,36) for az in range(-72,-28)),key=score)
    ax.view_init(*angle)
    for axis in (ax.xaxis,ax.yaxis,ax.zaxis):
        axis.set_pane_color((.97,.98,.99,.5))
        axis._axinfo["grid"]["color"] = (.8,.83,.86,.55)
    ax.add_collection3d(Poly3DCollection(dev[hull.simplices],facecolor=(.31,.66,.5,.13),
                                         edgecolor=(.13,.42,.31,.4),linewidth=.6,zorder=1))
    for group,marker,color,label in [("train","o","#135dab","Train"),("test","^","#c2510a","Test")]:
        for inside in [True,False]:
            g=data[(data.partition==group)&(data.inside_3D==inside)]
            ax.scatter(*g[X].values.T,marker=marker,s=46 if inside else 32,depthshade=False,
                       facecolor=color if inside else "none",edgecolor=color,linewidth=1.3,
                       zorder=3 if inside else 2,label=f"{label} · {'inside' if inside else 'outside'} ({len(g)})")
    for group,marker,color,label in [("development","s","#152533","Development (15)"),
                                      ("holdout","*","#a40064","Case 4 (4)")]:
        g=data[data.partition==group]
        ax.scatter(*g[X].values.T,marker=marker,s=66 if marker=="s" else 155,depthshade=False,
                   color=color,edgecolor="white",linewidth=.75,zorder=4,label=label)
    handles,_=ax.get_legend_handles_labels()
    handles.append(Patch(facecolor="#c6dfd2",edgecolor="#49836c",label=f"3D hull ({volume:.2%})"))
    fig.legend(handles=handles,loc="center left",bbox_to_anchor=(.702,.51),frameon=False,
               fontsize=12,labelspacing=1.07,handletextpad=.6)
    for ext in ["pdf","png"]:
        fig.savefig(OUT/f"coverage_3d.{ext}",dpi=300)


if __name__=="__main__":
    main()
