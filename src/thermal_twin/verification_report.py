"""Audit the solved M0 cases. No measured temperatures enter the analysis."""
from pathlib import Path
import math
import tempfile

import numpy as np
import pandas as pd

from thermal_twin import cfd, m0_report as audit
from thermal_twin.verification import ROOT, OUT, WINDOWS, load, usage, baseline

QOIS = ("CPU1_max_C","CPU2_max_C","T_max_C","outlet_C","dp_Pa")
LEVELS = ("coarse","medium","fine")
KINDS = ("reference","warm","relax","tight","short","extended","linearUpwind","thermal_scheme")


def read_fields(case):
    # Isolate the history writer from the immutable source case.
    with tempfile.TemporaryDirectory() as work:
        for path in case.iterdir():
            if path.name!="history.csv":
                (Path(work)/path.name).symlink_to(path.resolve())
        return audit.report(Path(work),Path(work),batch=True)


def quantities(case, flow, label, sid):
    """Combine the final flow and thermal passes, excluding inactive h iterations."""
    case, flow = Path(case), Path(flow)
    meta = read_fields(case)
    data = meta["inputs"]
    n = meta["config"]["iterations"]
    fcfg = load(flow/"inputs.json")["config"]
    nf = fcfg["iterations"]
    hist = audit.history(flow,nf)
    residuals = hist[["Ux_initial","Uy_initial","p_rgh_initial","k_initial","omega_initial"]]
    heat = audit.history(case,n)
    max_res = max(residuals.tail(100).max().max(),heat.h_initial.tail(100).max())
    span = max(meta["last_100_span_K"].values())
    geo = audit.geometry(case,"Air")[1]
    result = meta["results"]
    for field in ("p","phi","U"):
        original = audit.read_value(flow/str(nf)/"Air"/field,vector=field=="U")
        saved = audit.read_value(case/str(n)/"Air"/field,vector=field=="U")
        if not np.allclose(original,saved,rtol=1e-9,atol=1e-11):
            raise ValueError(f"{label} changed frozen {field}")
    def bulk(path):
        return audit.transport(path/"Air",geo,data,meta["config"]["air"])
    old_air = bulk(case/str(n-meta["config"]["write_interval"]))
    prev = flow/str(nf-fcfg["write_interval"])/"Air/p"
    def pressure(patch):
        area = geo[patch][1]
        return np.average(np.broadcast_to(audit.read_value(prev,patch),area.shape),weights=area)
    dp_change = abs(pressure("inlet")-pressure("outlet")-result["dp_Pa"])
    outlet_change = abs(old_air["outlet_C"]-result["outlet_C"])
    passed = (all(audit.quality(meta).values()) and max_res<1e-5
              and outlet_change<.01 and dp_change<.001*abs(result["dp_Pa"]))
    # The original accepted run is fully simultaneous. New runs time each stage separately.
    if flow==case:
        seconds = meta["solver_wall_s"]
    else:
        seconds = usage(case)["wall_s"] + float((flow/"runtime_s").read_text())
    if label.endswith("_fine_extended"):
        # The intermediate heat audit at 2600 is additional verification work.
        first_flow = ROOT/(sid+"_fine_flow")
        seconds += usage(first_flow)["wall_s"]
        nf += load(first_flow/"inputs.json")["config"]["iterations"]
    row = dict(window=sid,run=label,mesh=fcfg["level"],flow_steps=nf,heat_steps=n,
               P_W=data["P_W"],T_inlet_C=data["T_inlet_C"],S_fraction=data["S"],Q_m3_h=data["Q_m3_h"],
               **meta["temperatures"],rise_K=meta["temperatures"]["T_max_C"]-data["T_inlet_C"],
               **result,source_W=sum(meta["integrated_sources_W"].values()),
               worst_region_W=max(map(abs,meta["regional_imbalance_W"].values())),
               worst_contact_W=max(map(abs,meta["interface_error_W"].values())),
               max_jump_K=max(meta["max_interface_jump_K"].values()),
               max_y_plus=max(v[1] for v in meta["yPlus_min_max_mean"].values()),
               span_K=span,dp_drift_Pa=dp_change,outlet_drift_K=outlet_change,
               last100_residual=max_res,solver_s=seconds,accepted=bool(passed))
    meta["flow_final_residuals"]=residuals.iloc[-1].to_dict()
    meta["flow_last100_max"]=float(residuals.tail(100).max().max())
    meta["audit_label"]=label
    meta["flow_time_s"]=seconds-meta["solver_wall_s"] if flow!=case else None
    meta["active_flow_steps"]=nf
    meta["accepted"]=bool(passed)
    cfd.save(OUT/f"{label}.json",meta)
    return row


def refinement(a,b):
    """Relative thermal errors use the finer rise, never absolute temperature."""
    da = abs(b["rise_K"]-a["rise_K"])
    dr = da/abs(b["rise_K"])
    dp = abs(a["dp_Pa"]-b["dp_Pa"])/abs(b["dp_Pa"])
    outlet = abs(a["outlet_C"]-b["outlet_C"])
    socket_changes = {}
    for key in ("CPU1_max_C","CPU2_max_C"):
        if key in b:
            change = b[key]-a[key]
            socket_changes[key[:4]+"_delta_K"] = change
            socket_changes[key[:4]+"_abs_pct"] = abs(100*change/(b[key]-b["T_inlet_C"]))
    return dict(**socket_changes,window=a["window"],pair=a["mesh"]+"-"+b["mesh"],peak_change_K=da,
                peak_change_pct=100*dr,dp_change_pct=100*dp,outlet_change_K=outlet,
                accepted=bool(a["accepted"] and b["accepted"] and dr<=.01 and da<=1
                              and dp<=.01 and outlet<=.1))


def richardson(values, uncertainty):
    """Conditional three-grid estimate for r=2. Require a resolved, consistent trend."""
    c,m,f = values
    d1,d2 = c-m,m-f
    if min(abs(d1),abs(d2)) <= 10*uncertainty:
        return {"reason":"change at drift or precision floor"}
    if d1*d2<=0 or abs(d2)>=abs(d1):
        return {"reason":"oscillating or noncontracting"}
    p = math.log2(d1/d2)
    if not .5<=p<=1.5:
        return {"reason":"order outside first-order screening band","p":p}
    correction = (f-m)/(2**p-1)
    return dict(reason="conditional",p=p,limit=f+correction,
                fine_GCI_pct=125*abs(correction/f))


def estimates(grids):
    results = []
    for field in QOIS:
        candidates = []
        for sid in WINDOWS:
            seq = [grids[sid,level] for level in LEVELS]
            values = [r[field]-(0 if field=="dp_Pa" else r["T_inlet_C"]) for r in seq]
            key = {"dp_Pa":"dp_drift_Pa","outlet_C":"outlet_drift_K"}.get(field,"span_K")
            drift = max(1e-5,max(r[key] for r in seq))
            if field.startswith("CPU") or field=="T_max_C":
                drift = max(drift,max(r["socket_drift_K"] for r in seq))
            estimate = richardson(values,drift) if all(r["accepted"] for r in seq) else {"reason":"iteration check failed"}
            candidates.append(dict(window=sid,quantity=field,**estimate))
        # Avoid extrapolation when the apparent orders do not replicate across conditions.
        if not all(r["reason"]=="conditional" for r in candidates) or abs(candidates[0]["p"]-candidates[1]["p"])>.3:
            for r in candidates:
                if r["reason"]=="conditional":
                    r["reason"]="order not reproduced across windows"
                    del r["limit"],r["fine_GCI_pct"]
        results.extend(candidates)
    return results


def costs(bench):
    """Throughput estimates include rounding to a whole final batch per split."""
    rows = []
    for workers,subset in bench.groupby("workers"):
        wall = subset.elapsed_s.iloc[0]
        if len(subset)!=workers or not subset.accepted.all():
            raise ValueError("Incomplete benchmark")
        row = dict(workers=workers,batch_s=wall,solver_mean_s=subset.wall_s.mean(),
                   jobs_h=3600*workers/wall,core_pct=100*(subset.cpu_s/subset.wall_s).sum(),
                   peak_rss_MiB=subset.rss_MiB.max(),sum_peaks_MiB=subset.rss_MiB.sum())
        for size in (50,75,100,150):
            row[f"train{size}_test50_h"] = (math.ceil(size/workers)+math.ceil(50/workers))*wall/3600
        for extra in (25,50):
            row[f"additional{extra}_h"] = math.ceil(extra/workers)*wall/3600
        rows.append(row)
    summary = pd.DataFrame(rows)
    summary["speedup"] = summary.jobs_h/summary.jobs_h.iloc[0]
    summary["efficiency"] = summary.speedup/summary.workers
    return summary


def collect():
    OUT.mkdir(parents=True,exist_ok=True)
    records = {}

    def add(name,sid,source=None,case=None):
        directory = ROOT/name if case is None else case
        record = quantities(directory,source or ROOT/(name+"_flow"),name,sid)
        records[name] = record
        return record

    grids,checks,perturb,checkpoints = {},[],[],[]
    for sid in WINDOWS:
        source = baseline(sid)
        base = add(sid+"_coarse",sid,source,source)
        grids[sid,"coarse"] = base
        old = source/"1000"
        base["socket_drift_K"] = max(abs(audit.read_value(old/cpu/"T").max()-273.15-base[cpu+"_max_C"])
                                      for cpu in ("CPU1","CPU2"))
        base["accepted"] = bool(base["accepted"] and base["socket_drift_K"]<.1)
        for a,b in zip(LEVELS,LEVELS[1:]):
            name = sid+"_"+b
            if b=="fine":
                add(name,sid)
                name += "_extended"
            current = grids[sid,b] = add(name,sid)
            prev = read_fields(ROOT/f"{sid}_{b}_previous")
            drift = max(abs(current[k]-prev["temperatures"][k]) for k in QOIS[:2])
            current["socket_drift_K"] = drift
            current["accepted"] = bool(current["accepted"] and drift<.1 and all(audit.quality(prev).values()))
            checkpoints.append(dict(window=sid,mesh=b,flow_step=current["flow_steps"]-200,
                                    **prev["temperatures"],energy_error=prev["results"]["energy_error_fraction"],
                                    previous_heat_ok=all(audit.quality(prev).values()),max_socket_drift_K=drift))
            file = OUT/f"{name}.json"
            cfd.save(file,dict(load(file),socket_drift_K=drift,accepted=current["accepted"]))
            checks.append(refinement(grids[sid,a],grids[sid,b]))
        for tag,key,sign in (("plus_P","P_W",1),("plus_T","T_inlet_C",1),("plus_S","S_fraction",-1)):
            case = add(sid+"_"+tag,sid,None if tag=="plus_S" else source)
            step = case[key]-base[key]
            diff = case["T_max_C"]-base["T_max_C"]
            assert step>0 and all(case[k]==base[k] for k in ("P_W","T_inlet_C","S_fraction") if k!=key)
            perturb.append(dict(window=sid,variable=key,step=step,base_C=base["T_max_C"],
                                perturbed_C=case["T_max_C"],delta_K=diff,slope=diff/step,
                                sign_consistent=sign*diff>=0,accepted=case["accepted"] and base["accepted"]))
    sid = WINDOWS[0]
    base = grids[sid,"coarse"]
    split = add("split_check",sid,baseline(sid))
    sens = []
    medium_flow = ROOT/(sid+"_medium_flow")
    other = [add("medium_linearUpwind",sid),add("medium_thermal_scheme",sid,medium_flow),
             add("coarse_blend",sid,ROOT/"reference_flow"),add("medium_blend",sid,medium_flow)]
    for r in [split]+[add(k,sid) for k in KINDS]+other:
        base = grids[sid,r["mesh"]]
        sens.append({**r,"delta_peak_K":r["T_max_C"]-base["T_max_C"],
                     "delta_outlet_K":r["outlet_C"]-base["outlet_C"],
                     "delta_pressure_pct":100*(r["dp_Pa"]/base["dp_Pa"]-1)})
    for record in records.values():
        if record["run"] in ("ss_0008_plus_P","ss_0008_plus_T","ss_0012_plus_P","ss_0012_plus_T","split_check","coarse_blend","medium_blend","medium_thermal_scheme"):
            record["incremental_solver_s"] = usage(ROOT/record["run"])["wall_s"]
        else:
            record["incremental_solver_s"] = record["solver_s"]
    runs = load(ROOT/"benchmark.json")
    for run in runs:
        r = add(run["name"],sid)
        run.update(accepted=r["accepted"],T_max_C=r["T_max_C"],dp_Pa=r["dp_Pa"])
    data = pd.DataFrame(records.values())
    data[["run","source_W","inlet_kg_s","outlet_kg_s","net_out_W","energy_error_fraction",
          "mass_error_fraction","worst_region_W","worst_contact_W","max_jump_K","accepted"]].to_csv(
          OUT/"conservation.csv",index=False,float_format="%.12g")
    for name,rows in (("checkpoints",checkpoints),("mesh",grids.values()),("refinement",checks),("extrapolation",estimates(grids)),
                      ("perturbations",perturb),("sensitivity",sens),("benchmark_jobs",runs),
                      ("all_cases",records.values()),("costs",costs(pd.DataFrame(runs)))):
        pd.DataFrame(rows).to_csv(OUT/f"{name}.csv",index=False,float_format="%.12g")


if __name__=="__main__":
    collect()
