"""Read-only comparison of frozen surrogates with the archived Case 4 primary chain."""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from thermal_twin import surrogate_freeze as frozen, validation_v1 as gate
from thermal_twin.m0_plots import save
from thermal_twin.sampling_report import BLUE, TEAL, ORANGE, INK, panels

OUT = Path("results/experimental_surrogates")/frozen.VERSION
ARCHIVE = "bdddab827f0ef6aa10d7564ced986ce487ab22525b4bcd13e902d627d83f4839"
COLS = list(frozen.pce.INPUTS)
ID = gate.ID


def archived():
    manifest = gate.OUT/"manifest.json"
    if frozen.sha(manifest)!=ARCHIVE:
        raise ValueError("Unexpected Prompt 13 manifest")
    hashes = gate.load(manifest)["hashes"]
    source = gate.OUT/"primary.csv"
    for path in (source,gate.SPEC):
        if frozen.sha(path)!=hashes[str(path)]:
            raise ValueError(f"Changed archive {path}")
    if frozen.verify()["sha256"]["cfd.json"]!=hashes[str(gate.SPEC)]:
        raise ValueError("CFD version mismatch")
    d = pd.read_csv(source)
    if (list(d[ID])!=gate.IDS or not d.case_id.eq(4).all() or not d["mode"].eq("primary").all()
            or not d.classification.isin(gate.GROUPS["all"]).all()):
        raise ValueError("Unexpected validation partition")
    cols = [ID,"case_id","operating_period_id","start_time","end_time","sample_count",
            "classification","inside_hull","run_id",*COLS,"Q_m3_h",gate.OBS["peak"],"T_max_C"]
    return d[cols].rename(columns={gate.OBS["peak"]:"experimental_C","T_max_C":"CFD_C"})


def evaluate(d):
    d = d.copy()
    x = d[COLS].to_numpy()
    if not np.isfinite(d[COLS+["experimental_C","CFD_C"]]).all().all():
        raise ValueError("Incomplete observation")
    d["CFD_error_K"] = d.CFD_C-d.experimental_C
    pairs = [("CFD_C","experimental_C")]
    for role, name in frozen.ROLES.items():
        model = frozen.load_frozen(role)
        outside = (x<model.bounds[:,0]) | (x>model.bounds[:,1])
        valid = ~outside.any(axis=1)
        d["inside_reference"] = valid
        d["outside_axes"] = [",".join(np.array(COLS)[m]) for m in outside]
        pred = name+"_C"
        d[pred] = np.nan
        if valid.any():
            d.loc[valid,pred] = model.predict(x[valid])
        delta, total = name+"_approx_K",name+"_total_K"
        d[delta] = d[pred]-d.CFD_C
        d[total] = d[pred]-d.experimental_C
        d[name+"_under_K"] = (-d[total]).clip(lower=0)
        np.testing.assert_allclose(d[total],d.CFD_error_K+d[delta],rtol=0,atol=1e-12)
        pairs.extend([(pred,"experimental_C"),(pred,"CFD_C")])
    scores = []
    for group, labels in gate.GROUPS.items():
        subset = d[d.classification.isin(labels)]
        for pred,ref in pairs:
            a = subset.dropna(subset=[pred])
            scores.append(dict(group=group,prediction=pred,reference=ref,eligible=len(subset),
                               **gate.stats(a[ref],a[pred])))
    return d,pd.DataFrame(scores)


def main():
    d,scores = evaluate(archived())
    OUT.mkdir(exist_ok=True,parents=True)
    d.to_csv(OUT/"windows.csv",index=False)
    scores.to_csv(OUT/"metrics.csv",index=False)
    gate.cfd.save(OUT/"provenance.json",dict(surrogate_manifest=frozen.MANIFEST,
                  prompt13_manifest=ARCHIVE,primary=frozen.ROLES["primary"],
                  source=str(gate.OUT/"primary.csv"),groups=gate.GROUPS,
                  error="prediction minus reference in K",nrmse="100 RMSE / within-group reference range"))
    plots(d)


def plots(d):
    d = d.sort_values("experimental_C")
    np.testing.assert_array_equal(d.pi_pce_C,d.standard_pce_C)
    labels = d[ID].str[-2:].tolist()
    pos = np.arange(len(d))
    colors = np.where(d.classification.isin(gate.GROUPS["normal"]),TEAL,ORANGE)
    fig,axes = plt.subplots(1,3,figsize=(10.5,4.35),layout="constrained",sharey=True)
    for ax,col,title in zip(axes,["CFD_C","standard_pce_C","pi_pce_C"],["Frozen M1","Standard PCE","PI-PCE"]):
        ax.plot([54,110],[54,110],ls="--",color=INK,lw=1)
        ax.scatter(d.experimental_C,d[col],c=colors,s=55)
        for label,x,y in zip(labels,d.experimental_C,d[col]):
            ax.annotate(label,(x,y),xytext=(5,-9),textcoords="offset points")
        ax.set(xlabel="Measured maximum (°C)",title=title,aspect="equal",xlim=(54,110),ylim=(54,110))
    axes[0].set_ylabel("Predicted peak (°C)")
    fig.suptitle("Case 4   |   Teal = no apparent throttling     ·     Orange = suspected throttling",color=INK)
    save(fig,OUT,"parity")
    fig,(a,b) = panels()
    a.scatter(pos,d.experimental_C,c=INK,s=60,label="Measurement")
    a.scatter(pos,d.CFD_C,facecolors="none",edgecolors=BLUE,s=140,label="CFD")
    a.scatter(pos,d.pi_pce_C,c=ORANGE,marker="x",s=50,label="Both cubics")
    a.set(ylabel="Maximum temperature (°C)",title="Case 4 predictions")
    a.legend(frameon=False)
    b.axhline(0,color=INK,lw=1)
    for offset,col,c,label in [(-.18,"CFD_error_K",BLUE,"CFD"),(.18,"pi_pce_total_K",TEAL,"Both cubics")]:
        bars = b.bar(pos+offset,d[col],width=.35,color=c,label=label)
        b.bar_label(bars,fmt="%+.2f",fontsize=8,padding=3)
    b.set(title="Signed residuals",ylabel="Prediction − measured (K)",ylim=(-1.1,12))
    b.legend(frameon=False)
    for ax in (a,b):
        ax.set(xticks=pos,xticklabels=labels,xlabel="Window ID suffix, ordered by measured temperature")
    save(fig,OUT,"case4")
    fig,(a,b) = panels()
    for ax,col,title,c in [(a,"CFD_error_K","CFD − measured (K)",BLUE),
                           (b,"pi_pce_approx_K","Either cubic − CFD (K)",TEAL)]:
        ax.axhline(0,color=INK,lw=1)
        bars = ax.bar(pos,d[col],color=c,width=.6)
        ax.bar_label(bars,fmt="%+.3f",padding=4)
        ax.margins(y=.2)
        ax.set(xticks=pos,xticklabels=labels,xlabel="Case 4 window suffix",title=title)
    fig.suptitle("Signed components add to the total error   |   Separate vertical scales",color=INK)
    save(fig,OUT,"decomposition")
    fig,(a,b) = panels()
    for ax,col,title in [(a,"CFD_C","Frozen M1"),(b,"pi_pce_C","Standard PCE and PI-PCE")]:
        ax.axhline(0,color=INK,lw=1)
        diff = d.experimental_C-d[col]
        ax.scatter(d.experimental_C,diff,c=colors,s=65)
        for x,y in zip(d.experimental_C,diff):
            ax.annotate(f"{y:+.3f}",(x,y),xytext=(0,9),ha="center",textcoords="offset points")
        ax.set(title=title,xlabel="Measured maximum (°C)",xlim=(54,98),ylim=(-12,2))
    a.set_ylabel("Measured − predicted (K)")
    fig.suptitle("Positive values indicate underprediction   |   Orange marks suspected throttling",color=INK)
    save(fig,OUT,"underprediction")


if __name__=="__main__":
    main()
