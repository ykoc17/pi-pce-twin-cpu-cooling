"""Descriptive F/S comparison. Run from the repository root with the Linux environment."""
import csv
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from configs.data_config import INPUT_COLUMNS, LEGACY_INPUT_COLUMNS
from thermal_twin.setpoint import load_development

P, T, S = INPUT_COLUMNS
F = LEGACY_INPUT_COLUMNS[2]
CASE = "case_id"
OUT = ROOT / "results/01_audit/f-s-relationship"
COLORS = {1:"#1268a0", 2:"#cf5c10", 3:"#00846f", 5:"#824ca1"}
MARKERS = dict(zip(COLORS, "os^D"))
INK = "#18364a"


def read_cases(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return pd.DataFrame([{CASE:int(float(row[CASE])), **{c:row[c] for c in columns}}
                             for row in csv.DictReader(stream)
                             if row[CASE] and float(row[CASE]) in COLORS])


def measurements():
    split = json.loads((ROOT/"configs/experiments/validation.json").read_text())
    assert set(split["development"]) == set(COLORS) and split["held_out"] == [4]
    file = ROOT/"data/raw/ocp_air_cooling_5min.csv"
    dictionary = pd.read_csv(file.with_name("DATA_DICTIONARY.csv"))
    units = dictionary[dictionary.file == file.name].set_index("column").unit
    assert units[F] == "unverified" and units[S] == "fraction"
    raw = read_cases(file, ["time_local", F, S])
    raw[[F,S]] = raw[[F,S]].astype(float)
    raw.time_local = pd.to_datetime(raw.time_local)
    assert raw.time_local.is_unique and np.isfinite(raw[[F,S]]).all().all()
    assert raw[S].between(0,1).all()
    keys = ["observation_id","operating_period_id",CASE,"start_time","end_time","sample_count"]
    original = read_cases(ROOT/"data/processed/steady_state.csv",[k for k in keys if k != CASE]+[P,T,F])
    dev = load_development(ROOT)[keys+[P,T,F,S]].copy()
    for col in keys+[P,T,F]:
        if col not in ("observation_id","start_time","end_time"):
            original[col] = pd.to_numeric(original[col])
    pd.testing.assert_frame_equal(original[keys+[P,T,F]],dev.drop(columns=S),check_dtype=False,rtol=1e-10)
    for name in (F,S):
        dev[name+"_raw_mean"] = np.nan
    used = set()
    for i, row in dev.iterrows():
        sample = raw.loc[(raw[CASE]==row[CASE]) & raw.time_local.between(row.start_time,row.end_time)]
        expected = pd.date_range(row.start_time,row.end_time,freq="5min")
        assert expected.equals(pd.DatetimeIndex(sample.time_local))
        assert len(sample)==row.sample_count and used.isdisjoint(sample.index)
        used.update(sample.index)
        for name in (F,S):
            dev.loc[i,name+"_raw_mean"] = sample[name].mean()
    for name in (F,S):
        np.testing.assert_allclose(dev[name],dev[name+"_raw_mean"],rtol=0,atol=1e-11)
    assert len(raw)==999 and len(dev)==15
    return raw,dev


def summarize(raw,dev):
    stats = []
    for label,frame in [("five_minute",raw),("steady",dev)]:
        for case,d in [("pooled",frame),*frame.groupby(CASE)]:
            stats.append(dict(level=label,case_id=case,n=len(d),F_min=d[F].min(),F_max=d[F].max(),
                              S_min=d[S].min(),S_max=d[S].max(),
                              pearson=d[F].corr(d[S]) if len(d)>2 else None,
                              spearman=d[F].corr(d[S],"spearman") if len(d)>2 else None))
    pd.DataFrame(stats).to_csv(OUT/"association.csv",index=False)
    for method in ["pearson","spearman"]:
        x = dev[[P,T,F,S]].copy()
        x.columns = ["P_W","T_inlet_C","F","S_fraction"]
        x.corr(method).to_csv(OUT/(method+"_steady.csv"))
    dev.to_csv(OUT/"window_check.csv",index=False)
    coverage = {}
    for name,col in [("F",F),("S",S)]:
        x = dev[[P,T,col]]
        unit = (x-x.min())/(x.max()-x.min())
        hull = ConvexHull(unit)
        coverage[name] = dict(hull_fraction=hull.volume,
                              hull_vertices=sorted(dev.iloc[hull.vertices].observation_id),
                              max_abs_mean_difference=float((dev[col]-dev[col+"_raw_mean"]).abs().max()))
    (OUT/"coverage.json").write_text(json.dumps(coverage,indent=2)+"\n")
    return coverage


def points(ax,g,c,x,y):
    ax.scatter(g[x],g[y],marker=MARKERS[c],s=39,color=COLORS[c],edgecolor="white",lw=.65,zorder=3)


def save(fig,stem,raw=False):
    handles = [Line2D([],[],marker=MARKERS[c],color=COLORS[c],ls="none",label=f"Case {c}") for c in COLORS]
    if raw:
        handles.insert(0,Line2D([],[],marker=".",ls="none",color="#788991",label="5-minute pairs"))
    fig.legend(handles=handles,ncol=len(handles),loc="lower center",frameon=False,handletextpad=.3)
    for ext in ["pdf","png"]:
        fig.savefig(OUT/f"{stem}.{ext}",dpi=400,facecolor="white")
    plt.close(fig)


def figures(raw,dev):
    plt.rcParams.update({"font.size":9,"axes.labelcolor":INK,"text.color":INK,
                         "axes.edgecolor":"#9aacb7","axes.spines.top":False,"axes.spines.right":False,
                         "axes.grid":True,"grid.color":"#e0e8ed","grid.linewidth":.6,
                         "axes.axisbelow":True,"pdf.fonttype":42})
    fig,(a,b)=plt.subplots(1,2,figsize=(8,4.1))
    fig.subplots_adjust(left=.085,right=.97,bottom=.245,top=.85,wspace=.31)
    a.set_title("A   Measured pairs and window means",loc="left",weight="bold",fontsize=10)
    b.set_title("B   Same windows, different spacing",loc="left",weight="bold",fontsize=10)
    a.scatter(raw[F],raw[S],s=7,color="#788991",alpha=.32,lw=0)
    a.set(xlabel="Raw fan signal F (unit unverified)",ylabel="Measured setpoint S (fraction)",
          xlim=(.07,.81),ylim=(.38,.965))
    a.text(.045,.94,f"5-minute pairs   n = {len(raw)}\nSpearman ρ = {raw[F].corr(raw[S],'spearman'):.3f}",
           transform=a.transAxes,va="top")
    ranked=dev.sort_values(F).copy()
    ranked["rank"]=np.arange(1,len(dev)+1)
    for col,ls in [(F,"--"),(S,"-")]:
        ranked[col]=(ranked[col]-ranked[col].min())/(ranked[col].max()-ranked[col].min())
        b.plot(ranked["rank"],ranked[col],ls,color=INK,lw=1.35,label="F" if col==F else "S")
    b.legend(loc="upper left",frameon=False,ncol=2)
    b.set(xlabel="Window rank by increasing F",ylabel="Fraction of each signal’s range",
          xticks=[1,3,5,7,9,11,13,15],ylim=(-.06,1.08))
    for c,g in dev.groupby(CASE):
        points(a,g,c,F,S)
    for c,g in ranked.groupby(CASE):
        for col in (F,S):
            points(b,g,c,"rank",col)
    save(fig,"fan_signals",True)
    fig,axes=plt.subplots(2,2,figsize=(8,5.25),sharex="col",sharey="row")
    fig.subplots_adjust(left=.105,right=.98,bottom=.19,top=.93,wspace=.13,hspace=.24)
    for i,signal in enumerate([F,S]):
        for j,var in enumerate([P,T]):
            ax=axes[i,j]
            for c,g in dev.groupby(CASE):
                points(ax,g,c,var,signal)
            ax.set_title(f"Pearson r = {dev[signal].corr(dev[var]):.3f}",loc="left",fontsize=10)
    axes[0,0].set_ylabel("F (unit unverified)")
    axes[1,0].set_ylabel("S (fraction)")
    axes[1,0].set_xlabel("Total CPU power P (W)")
    axes[1,1].set_xlabel("Inlet temperature (°C)")
    save(fig,"input_coverage")
    fig,axes=plt.subplots(2,2,figsize=(8,5.4))
    fig.subplots_adjust(left=.11,right=.97,bottom=.18,top=.93,wspace=.27,hspace=.48)
    for ax,(c,g) in zip(axes.flat,raw.groupby(CASE)):
        ax.scatter(g[F],g[S],color="#647b8d",alpha=.32,s=12,lw=0)
        points(ax,dev[dev[CASE]==c],c,F,S)
        rho=g[F].corr(g[S],"spearman")
        ax.set_title(f"Case {c}    ·    n = {len(g)}    ·    ρ = {rho:.3f}",loc="left",fontsize=10)
        ax.locator_params(axis="both",nbins=5)
    fig.supxlabel("Raw fan signal F (unit unverified)",y=.084,fontsize=10)
    fig.supylabel("Measured setpoint S (fraction)",x=.012,fontsize=10)
    save(fig,"within_cases",True)


if __name__=="__main__":
    OUT.mkdir(exist_ok=True,parents=True)
    raw,dev=measurements()
    print(summarize(raw,dev))
    figures(raw,dev)
