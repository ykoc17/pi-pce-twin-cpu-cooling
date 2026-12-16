"""Audit M0 directly from v2512 ASCII solution fields and function objects."""
import json
import re

import numpy as np
import pandas as pd

from thermal_twin.mesh import REGIONS
from thermal_twin.mesh_checks import array, require


def read_value(path, patch=None, vector=False):
    text = path.read_text()
    if patch:
        text = re.search(r"\b"+patch+r"\s*\{([^{}]*)\}", text)[1]
    key = "value" if patch else "internalField"
    raw = re.search(r"\b"+key+r"\s+(.*?);", text, re.S)[1]
    if raw.startswith("nonuniform"):
        raw = raw.split("(",1)[1]
    else:
        raw = raw.removeprefix("uniform")
    vals = np.fromstring(raw.replace("("," ").replace(")"," "),sep=" ")
    return vals.reshape(-1,3) if vector else vals


def geometry(case, r):
    path = case/"constant"/r/"polyMesh"
    points = array(path/"points",3,float)
    faces = array(path/"faces",5,np.int32)[:,1:]
    owner = array(path/"owner",1,np.int32).ravel()
    patches = {}
    for patch, body in re.findall(r"(\w+)\s*\{([^{}]+)\}",(path/"boundary").read_text()):
        if patch=="FoamFile":
            continue
        start = int(re.search(r"startFace\s+(\d+)",body)[1])
        n = int(re.search(r"nFaces\s+(\d+)",body)[1])
        idx = slice(start,start+n)
        q = points[faces[idx]]
        if patch=="frontBack":
            lower = q[:,:,2].max(axis=1)==0
            xy = np.empty((n//2,4,2))
            xy[owner[idx][lower]] = q[lower,:,:2]
        else:
            area = np.linalg.norm(np.cross(q[:,1]-q[:,0],q[:,3]-q[:,0]),axis=1)
            patches[patch] = (owner[idx],area,q.mean(axis=1))
    return xy,patches


def history(case, n):
    log = (case/"solver.log").read_text()
    require(log.strip().endswith("End"),"Incomplete solver run")
    require("Solving energy coupled regions" in log,"Expected implicit coupling")
    rows = []
    for step in re.split("^Time = ",log,flags=re.M)[1:]:
        row = dict(iteration=int(step.split()[0]))
        for field,start,end,count in re.findall(
                r"Solving for (\w+), Initial residual = ([^,]+), Final residual = ([^,]+), No Iterations (\d+)",step):
            row[field+"_initial"] = float(start)
            row[field+"_final"] = float(end)
            row[field+"_linear_iterations"] = int(count)
        rows.append(row)
    hist = pd.DataFrame(rows)
    require(np.array_equal(hist.iteration,np.arange(1,n+1)) and not hist.isna().any().any(),"Incomplete residuals")
    for cpu in ("CPU1","CPU2"):
        for op in ("max","volAverage"):
            path = case/"postProcessing"/cpu/f"{cpu}_{op}/0/volFieldValue.dat"
            steps,temp = np.loadtxt(path,unpack=True)
            require(np.array_equal(steps,hist.iteration),"Missing temperature samples")
            hist[f"{cpu}_{op}_C"] = temp-273.15
    hist["T_max_C"] = hist[["CPU1_max_C","CPU2_max_C"]].max(axis=1)
    return hist


def surface_data(case, folder, name, n):
    path = case/"postProcessing"/folder/name/"0"
    rows = [s.split() for s in next(path.glob("*.dat")).read_text().splitlines() if s.startswith(str(n)+" ")]
    require(rows, f"Missing {name} at {n}")
    return {patch: list(map(float,stats)) for _,patch,*stats in rows}


def sources(case, data, last, alpha=0.5):
    log = (case/"solver.log").read_text()
    selected = re.findall(r"Source: cpuHeating\s+State: active\s+- selecting all cells\s+- selected (\d+) cell\(s\) with volume (\S+)",log)
    require(len(selected)==2,"Expected two CPU source selections")
    watts = {}
    for (r,vol),(count,v) in zip(data["volume_m3"].items(),selected):
        text = (case/"system"/r/"fvOptions").read_text()
        require("volumeMode specific;" in text and "selectionMode all;" in text,"Wrong source mode")
        q = float(re.search(r"h\s*\((\S+) 0\)",text)[1])
        cells = len(read_value(last/r/"T"))
        require(int(count)==cells and np.isclose(float(v),vol,atol=0,rtol=1e-8),"Source selection mismatch")
        watts[r] = q*vol
        target = data["P_W"]/9*(alpha if r=="CPU1" else 1-alpha)
        require(np.isclose(watts[r],target,rtol=1e-10,atol=1e-12),"Source power mismatch")
    return watts


def transport(air, patches, data, prop):
    inlet,ai,_ = patches["inlet"]
    outlet,ao,_ = patches["outlet"]
    def flux(patch,area):
        return np.broadcast_to(read_value(air/"phi",patch),area.shape)
    fi,fo = flux("inlet",ai),flux("outlet",ao)
    require(np.all(fi<0) and np.all(fo>0),"Check backflow before using upwind energy audit")
    t = read_value(air/"T")
    u = read_value(air/"U",vector=True)
    ti = read_value(air/"T","inlet").item()
    ui = read_value(air/"U","inlet",True)[0,0]
    require(np.isclose(ti,data["T_K"]) and np.isclose(ui,data["velocity_m_s"]),"Inlet mismatch")
    tout = np.average(t[outlet],weights=fo)
    pin,pout = [np.average(np.broadcast_to(read_value(air/"p",p),a.shape),weights=a)
                for p,a in (("inlet",ai),("outlet",ao))]
    cp = prop["Cp"]
    sensible = cp*fo.sum()*(tout-ti)
    kinetic = 0.5*(fo @ (u[outlet]**2).sum(axis=1)+fi.sum()*ui**2)
    return dict(inlet_kg_s=-fi.sum(),outlet_kg_s=fo.sum(),mass_error_fraction=(fo.sum()+fi.sum())/(-fi.sum()),
                outlet_C=tout-273.15,dp_Pa=pin-pout,sensible_W=sensible,kinetic_W=kinetic)


def report(case, out, *, batch=False):
    meta = json.loads((case/"inputs.json").read_text())
    cfg,data = meta["config"],meta["inputs"]
    n = cfg["iterations"]
    last = case/str(n)
    hist = history(case,n)
    geo = {r:geometry(case,r) for r in REGIONS}
    alpha = 0.5
    if "split" in cfg:
        from thermal_twin.m1 import share
        alpha = share(cfg["split"],data["P_W"])
    power = sources(case,data,last,alpha)
    result = transport(last/"Air",geo["Air"][1],data,cfg["air"])
    # Outward inlet conduction on the orthogonal grid, zero outlet gradient.
    cells,area,boundary = geo["Air"][1]["inlet"]
    dx = geo["Air"][0][cells,:,0].mean(axis=1)-boundary[:,0]
    alpha = cfg["air"]["mu"]/cfg["air"]["Pr"]+read_value(last/"Air/alphat","inlet")
    grad = (read_value(last/"Air/T")[cells]-data["T_K"])/dx
    result["inlet_conduction_out_W"] = cfg["air"]["Cp"]*np.sum(alpha*area*grad)
    result["net_out_W"] = result["sensible_W"]+result["kinetic_W"]+result["inlet_conduction_out_W"]
    aux = 0.
    if "auxiliary" in cfg:
        log = (case/"solver.log").read_text()
        if cfg["aux_distribution"]=="forward_flow":
            samples = np.array(re.findall(r"Integrated auxiliary watts (\S+)",log),dtype=float)
            require(len(samples)==n and np.allclose(samples,data["aux_air_W"],rtol=1e-9,atol=1e-10),
                    "Flow-weighted source mismatch")
            aux = float(samples[-1])
        else:
            match = re.search(r"Source: auxiliaryHeat\s+State: active\s+- selecting all cells\s+- selected (\d+) cell\(s\) with volume (\S+)",log)
            require(match and int(match[1])==len(geo["Air"][0]),"Auxiliary selection mismatch")
            text = (case/"system/Air/fvOptions").read_text().split("auxiliaryHeat")[-1]
            require("volumeMode specific;" in text,"Wrong auxiliary units")
            aux = float(re.search(r"h\s*\((\S+) 0\)",text)[1])*float(match[2])
        require(np.isclose(aux,data["aux_air_W"],rtol=1e-9,atol=1e-10),"Auxiliary integral mismatch")
        result.update(aux_air_W=aux,total_heat_W=sum(power.values())+aux)
    result["energy_error_fraction"] = result["net_out_W"]/(sum(power.values())+aux)-1
    heat,errors,jumps = {},{},{}
    contact = {}
    resistance = cfg.get("effects",{}).get("contact_m2K_W",0)
    for r in REGIONS:
        vals = surface_data(case,r,"flux_"+r,n)
        heat[r] = {p:v[-1] for p,v in vals.items()}
        for p in vals:
            if "_to_" not in p:
                continue
            b = p.split("_to_")[1]
            if b not in heat:
                continue
            reverse = b+"_to_"+r
            errors[p] = heat[r][p]+heat[b][reverse]
            def ordered(region,patch,field="T"):
                centres = geo[region][1][patch][2].round(12)
                values = np.broadcast_to(read_value(last/region/field,patch),(len(centres),))
                return values[np.lexsort(centres.T[::-1])]
            delta = ordered(r,p)-ordered(b,reverse)
            jumps[p] = float(np.max(np.abs(delta)))
            if resistance and r.startswith("SinkBase") and b.startswith("CPU"):
                q = ordered(r,p,"wallHeatFlux")
                qr = ordered(b,reverse,"wallHeatFlux")
                contact[p] = dict(mean_jump_K=float(-delta.mean()),
                                  law_error_K=float(np.max(np.abs(delta+resistance*q))),
                                  flux_error_W_m2=float(np.max(np.abs(q+qr))))
    require(len(errors)==6,"Missing interface")
    balance = {r:sum(heat[r].values())+power.get(r,0)-(result["net_out_W"] if r=="Air" else 0)
               for r in REGIONS}
    balance["Air"] += aux
    if resistance:
        require(len(contact)==2,"Missing finite contacts")
        meta["contact_checks"] = contact
    temperatures = hist.filter(regex="_C$").iloc[-1].to_dict()
    for r in power:
        t = read_value(last/r/"T")-273.15
        weights = np.ptp(geo[r][0],axis=1).prod(axis=1)
        require(np.isclose(max(t),temperatures[r+"_max_C"]) and
                np.isclose(np.average(t,weights=weights),temperatures[r+"_volAverage_C"]),"CPU field mismatch")
    span = hist.filter(regex="_C$").tail(100)
    meta.update(results=result, integrated_sources_W=power, temperatures=temperatures,
                heat_into_region_W=heat,regional_imbalance_W=balance,interface_error_W=errors,
                max_interface_jump_K=jumps,yPlus_min_max_mean=surface_data(case,"Air","yPlusAir",n),
                last_100_span_K=(span.max()-span.min()).to_dict(),
                final_initial_residuals=hist.filter(regex="_initial$").iloc[-1].to_dict(),
                solver_wall_s=float((case/"runtime_s").read_text()))
    if batch:
        hist.to_csv(case/"history.csv",index=False)
        return meta
    print(json.dumps(meta,indent=2))
    check_balance(meta)
    out.mkdir(exist_ok=True,parents=True)
    hist.to_csv(out/"history.csv",index=False)
    (out/"summary.json").write_text(json.dumps(meta,indent=2)+"\n")
    from thermal_twin.m0_plots import plot
    plot(geo,last,hist,out)


def quality(meta):
    result = meta["results"]
    checks = {
        "thermal_stationarity": max(meta["last_100_span_K"].values()) < 0.01,
        "residuals": max(meta["final_initial_residuals"].values()) < 1e-5,
        "mass": abs(result["mass_error_fraction"]) < 1e-5,
        "energy": abs(result["energy_error_fraction"]) < 0.001,
        "regions": max(map(abs,meta["regional_imbalance_W"].values())) < 0.02,
        "interfaces": max(map(abs,meta["interface_error_W"].values())) < 0.01,
        "contact": all(meta.get("contact_checks",{}).get(p,{}).get("law_error_K",jump)<0.01
                       for p,jump in meta["max_interface_jump_K"].items()),
    }


    if "contact_checks" in meta:
        checks["contact_flux"] = max(x["flux_error_W_m2"] for x in meta["contact_checks"].values())<0.1
    if "fin_exchange" in meta:
        checks.update(active_residuals=meta["last100_residual"]<1e-5,
                      pressure_stability=meta["dp_drift_Pa"]<0.001*abs(result["dp_Pa"]),
                      outlet_stability=meta["outlet_drift_K"]<0.01)
    return checks


def check_balance(meta):
    failed = [key for key, passed in quality(meta).items() if not passed]
    require(not failed, f"CFD balance or convergence check failed: {failed}")
