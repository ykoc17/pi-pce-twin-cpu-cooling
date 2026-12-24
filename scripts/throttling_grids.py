"""Reproduce the two additional Section 4.2 figures from stored classifications."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/29_throttling_grids"
LABELS = ["no apparent", "suspected", "strong", "indeterminate"]
COLORS = ListedColormap(["#c9e8e4", "#ffe0a6", "#f5b2ae", "#dedede"])
LEVEL = "nominal_proxy_fraction"


def save(fig, name):
    for ext in ["pdf", "png"]:
        fig.savefig(OUT/f"{name}.{ext}", dpi=320, bbox_inches="tight")
    plt.close(fig)


def grid(labels, text, size, ylabel, name, proxy=False):
    fig, ax = plt.subplots(figsize=size, layout="constrained")
    codes = labels.apply(lambda col: col.map(dict(zip(LABELS, range(4)))))
    ax.imshow(codes.to_numpy(float), cmap=COLORS, vmin=0, vmax=3, aspect="auto")
    for (i,j), value in np.ndenumerate(text.to_numpy()):
        ax.text(j, i, value if isinstance(value,str) else "—", ha="center", va="center")
    ax.set(yticks=range(len(labels)), yticklabels=labels.index, ylabel=ylabel)
    if proxy:
        ax.set(xticks=range(5), xticklabels=["Idle","25%","50%","75%","100%"],
               xlabel="Nominal proxy band")
    else:
        ax.set_xticks([])
        for x in np.arange(.5,4,1):
            ax.axvline(x,color="white",lw=2)
            ax.axhline(x,color="white",lw=2)
    save(fig, name)


def main():
    OUT.mkdir(exist_ok=True)
    windows = pd.concat([pd.read_csv(ROOT/f"data/derived/workload/{part}.csv",
                         usecols=["observation_id","case_id",LEVEL,"classification"])
                         for part in ["development","held_out"]]).sort_values("observation_id")
    assert windows.observation_id.tolist() == [f"ss_{i:04d}" for i in range(1,20)]
    assert windows.classification.value_counts().to_dict() == dict(zip(LABELS,[13,3,3]))
    archive = pd.read_csv(ROOT/"results/22_experimental_validation/M1-A-cubic-v1/all-cases/windows.csv")
    pd.testing.assert_frame_equal(windows.drop(columns=LEVEL).reset_index(drop=True),
        archive[["observation_id","case_id","classification"]],check_like=True)
    windows.to_csv(OUT/"windows.csv",index=False)
    held = windows.loc[windows.case_id==4].pivot(index="case_id",columns=LEVEL,values="classification")
    held = held.reindex(columns=[0,.25,.5,.75,1])
    assert held.count().sum()==4 and pd.isna(held.loc[4,.75])
    grid(held,held,(7,1.3125),"Held-out case","case4",proxy=True)
    windows["slot"] = windows.groupby("case_id").cumcount()
    windows["label"] = "Window "+windows.observation_id.str[-2:]+"\n"+windows.classification
    layout = windows.pivot(index="case_id",columns="slot",values=["classification","label"])
    grid(layout.classification,layout.label,(7,3.05),"Experimental case","all_windows")


if __name__=="__main__":
    with plt.rc_context({"pdf.fonttype":42,"font.size":9,"axes.spines.top":False,
                         "axes.spines.right":False,"axes.grid":False}):
        main()
