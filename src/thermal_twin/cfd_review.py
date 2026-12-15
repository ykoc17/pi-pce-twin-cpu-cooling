"""Export the small development commissioning record without opening test data."""
import gzip
import json
from pathlib import Path
import shutil

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from thermal_twin import cfd, cfd_batch, setpoint

OUT = Path("results/cfd_pipeline")


def export(dataset="M0-smoke",root=cfd.ROOT,out=OUT):
    base = root/"datasets"/dataset
    manifest = cfd_batch.load(base/"development/manifest.json")
    design = cfd_batch.load(base/"design.json")
    if not manifest or any(r["status"]!="success" for r in manifest.values()):
        raise ValueError("Expected completed development runs")
    out.mkdir(exist_ok=True,parents=True)
    for name in ("development/manifest.json","development/samples.csv","design.json"):
        shutil.copyfile(base/name,out/Path(name).name)
    rows = []
    curves = {}
    for sid,record in sorted(manifest.items()):
        folder = root/"development"/record["config_hash"]/record["run_id"]
        meta = cfd_batch.load(folder/"summary.json")
        job = cfd_batch.load(folder/"run.json")
        assert job["job"]["configuration"]==design["signature"]["configuration"]
        case = folder/"case"
        curves[sid] = pd.read_csv(case/"history.csv")
        with gzip.open(out/f"{sid}.log.gz","wb") as stream:
            stream.write((case/"solver.log").read_bytes())
        cfd.save(out/f"{sid}.json",meta)
        s = meta["inputs"]
        result = meta["results"]
        rows.append(dict(sample_id=sid,P_W=s["P_W"],T_inlet_C=s["T_inlet_C"],S_fraction=s["S"],
                         Q_m3_h=s["Q_m3_h"],T_max_C=meta["temperatures"]["T_max_C"],
                         outlet_C=result["outlet_C"],delta_p_CFD_Pa=result["dp_Pa"],
                         energy_error_fraction=result["energy_error_fraction"],
                         mass_error_fraction=result["mass_error_fraction"],solver_s=meta["solver_wall_s"]))
    pd.DataFrame(rows).to_csv(out/"comparison.csv",index=False,float_format="%.9g")
    # Keep unsuccessful attempts and their diagnostics separate from the sample table.
    failed = []
    development = setpoint.load_development()
    for path in sorted((root/"development").glob("*/*/run.json")):
        rec = cfd_batch.load(path)
        if rec["status"] not in ("failed","interrupted"):
            continue
        data = rec["job"]["inputs"]
        coords = [data[k] for k in cfd_batch.COLUMNS[1:]]
        match = development.loc[(development[setpoint.X]==coords).all(axis=1),"observation_id"]
        if len(match)!=1:
            continue
        rec["observation_id"] = match.iloc[0]
        if "backflow" in rec.get("error",""):
            n = str(rec["job"]["configuration"]["iterations"])
            phi = cfd.m0_report.read_value(path.parent/"case"/n/"Air/phi","outlet")
            rec.update(reverse_faces=int(sum(phi<0)),outlet_faces=len(phi),
                       reverse_kg_s=float(-phi[phi<0].sum()),net_kg_s=float(phi.sum()))
        failed.append(rec)
    cfd.save(out/"unsuccessful_attempts.json",failed)
    plot(rows,curves,out)


def plot(rows,curves,out):
    fig,(ax,bx) = plt.subplots(1,2,figsize=(10,5.5),layout="constrained")
    colors = ("#117386","#ae4b22","#635298")
    labels = [r["sample_id"] for r in rows]
    x = np.arange(len(rows))
    for j,key in enumerate(("T_inlet_C","outlet_C","T_max_C")):
        vals = [r[key] for r in rows]
        label = ("Inlet","Outlet","CPU peak")[j]
        bars = ax.bar(x+(j-1)*.25,vals,width=.24,color=("#88c7ce","#157689","#cb572b")[j],label=label)
        ax.bar_label(bars,fmt="%.0f",padding=3,fontsize=9)
    ax.set_xticks(x,labels)
    ax.set_ylim(0,1.3*max(r["T_max_C"] for r in rows))
    ax.set_ylabel("Temperature (°C)")
    ax.legend(ncol=3,loc="upper left",frameon=False,fontsize=9)
    for label,color in zip(labels,colors):
        hist = curves[label]
        bx.semilogy(hist.iteration,hist.filter(regex="_initial$").max(axis=1),color=color,label=label)
    bx.axhline(1e-5,color="#555555",ls="--",lw=1)
    bx.set(xlabel="SIMPLE iteration",ylabel="Largest initial residual")
    bx.legend(frameon=False,loc="upper right")
    for a,title in zip((ax,bx),("Fixed power, inactive fins","Convergence by window")):
        a.spines[["top","right"]].set_visible(False)
        a.set_title(title,loc="left",weight="bold",color="#193653")
        a.set_axisbelow(True)
        a.grid(axis="y",alpha=.2)
    for ext in ("pdf","png"):
        fig.savefig(out/f"comparison.{ext}",dpi=300)
    plt.close(fig)

    checks = []
    for sid in labels:
        m = cfd_batch.load(out/f"{sid}.json")
        checks.append([abs(m["results"]["mass_error_fraction"]),
                       abs(m["results"]["energy_error_fraction"]),
                       max(map(abs,m["regional_imbalance_W"].values())),
                       max(map(abs,m["interface_error_W"].values()))])
    fig,axes = plt.subplots(1,2,figsize=(10,4.1),layout="constrained")
    checks = np.array(checks)
    for i,(ax,title,keys) in enumerate(zip(axes,("Relative imbalance","Largest mismatch (W)"),
            (("Mass","Energy"),("Region","Interface")))):
        for j,key in enumerate(keys):
            ax.bar(x+(j-.5)*.32,checks[:,2*i+j],width=.32,label=key,color=colors[j])
        ax.set_xticks(x,labels)
        ax.set_yscale("log")
        ax.set_title(title,loc="left",weight="bold",color="#193653")
        ax.spines[["top","right"]].set_visible(False)
        ax.legend(loc="upper center",bbox_to_anchor=(.5,-.1),ncol=2,frameon=False)
    for ext in ("pdf","png"):
        fig.savefig(out/f"conservation.{ext}",dpi=300)
    plt.close(fig)


if __name__=="__main__":
    export()
