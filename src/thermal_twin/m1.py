"""Steady effective fins. Flow is independent of energy for M0 properties."""
import json
from pathlib import Path
import re
import shutil
import uuid

import numpy as np

from thermal_twin import m0, m0_report, mesh

CONFIG = Path("configs/cfd/M1.json")
SPLIT = Path("configs/cfd/power_split.json")
BOUNDS = {"D_m2_inv": (2e5,5e6), "F_m_inv": (0,25), "H_W_m3K": (3000,40000)}
LIMITS = {"eta_Q":(.7,1.3),"air_heat_fraction":(0,1),"contact_m2K_W":(0,2e-4)}


def validate(cfg):
    from thermal_twin import cfd
    m0.validate(cfg)
    if "split" in cfg:
        share(cfg["split"],cfg["split"].get("range_W",[1])[0])
    for k,bounds in BOUNDS.items():
        cfd.number(k,cfg["fin"][k],*bounds)
    for k,value in cfg.get("effects",{}).items():
        cfd.number(k,value,*LIMITS[k])
    if cfg["iterations"] < 2*cfg["write_interval"]:
        raise ValueError("M1 requires two flow writes for stability checks")


def drag(fin):
    d,f = fin["D_m2_inv"],fin["F_m_inv"]
    return "".join(f"""
drag{i}
{{
    type explicitPorositySource;
    explicitPorositySourceCoeffs
    {{
        selectionMode cellZone;
        cellZone FinZone{i};
        type DarcyForchheimer;
        d ({d} {d} {d});
        f ({f} {f} {f});
        coordinateSystem {{ origin (0 0 0); e1 (1 0 0); e3 (0 0 1); }}
    }}
}}
""" for i in (1,2))


def flow(cache,cfg,point):
    """Reuse a completed pressure/velocity solution only for identical rendered inputs."""
    from thermal_twin import cfd
    from thermal_twin.verification import edit
    cache.mkdir(parents=True,exist_ok=True)
    case = cache/uuid.uuid4().hex
    m0.prepare(case,cfg,point)
    m0.dictionary(case/"system/Air/fvOptions",drag(cfg["fin"]))
    edit(case/"system/Air/fvSolution",'    "(U|k|omega|rho|h.*)"',
         '    h { solver PBiCGStab; preconditioner DILU; tolerance 2; relTol 0; }\n    "(U|k|omega|rho)"')
    files = {str(p.relative_to(case)):cfd.digest(p.read_bytes())
             for part in ("0","constant","system") for p in (case/part).rglob("*") if p.is_file()}
    key = cfd.digest([files,cfd.version()])
    with cfd.lock(cache/key):
        ref = cache/key/"completed.json"
        if ref.exists():
            previous = cache/json.loads(ref.read_text())["case"]
            if (previous/str(cfg["iterations"])/"Air/phi").exists():
                shutil.rmtree(case)
                return previous
        cfd.solve(case,cfg)
        cfd.save(ref,dict(case=case.name,files=files))
    return case


def weighted_heat(watts):
    """Add the prescribed heat in proportion to forward superficial speed."""
    return """
            if (mesh_.name() == "Air")
            {
                const auto& u = air.lookupObject<volVectorField>("U");
                scalar norm = 0, sumQ = 0;
                forAll(u,i) norm += air.V()[i]*max(u[i].x(),scalar(0));
                if (norm <= SMALL) FatalErrorInFunction << "No forward flow" << abort(FatalError);
                forAll(u,i)
                {
                    const scalar q = WATTS*air.V()[i]*max(u[i].x(),scalar(0))/norm;
                    eqn.source()[i] -= q;
                    sumQ += q;
                }
                Info << "Integrated auxiliary watts " << sumQ << endl;
            }
""".replace("WATTS",repr(watts))


def exchange(cfg,added=""):
    # Common h(T) in all five regions. fvOptions is on the RHS of the energy equation.
    coeff = cfg["fin"]["H_W_m3K"]/cfg["air"]["Cp"]
    return """
finExchange
{
    type scalarCodedSource;
        selectionMode all;
        fields (h);
        name heatwiseFin;
        codeCorrect #{ #};
        codeConstrain #{ #};
        codeAddSupRho
        #{
            const auto& air = mesh_.time().lookupObject<fvMesh>("Air");
ADDED            for (const word& id : wordList({"1","2"}))
            {
                const word baseName("SinkBase" + id);
                if (mesh_.name() != "Air" && mesh_.name() != baseName) continue;
                const auto& base = mesh_.time().lookupObject<fvMesh>(baseName);
                const auto& zone = air.cellZones()["FinZone" + id];
                const auto& ha = air.lookupObject<volScalarField>("h");
                const auto& hb = base.lookupObject<volScalarField>("h");
                scalar va=0, vb=0, ea=0, eb=0;
                for (label i : zone)
                {
                    va += air.V()[i];
                    ea += air.V()[i]*ha[i];
                }
                forAll(hb,i)
                {
                    vb += base.V()[i];
                    eb += base.V()[i]*hb[i];
                }
                const scalar k = COEFFICIENT;
                if (mesh_.name() == "Air")
                {
                    for (label i : zone)
                    {
                        eqn.diag()[i] -= k*air.V()[i];
                        eqn.source()[i] -= k*air.V()[i]*(eb/vb);
                    }
                }
                else
                {
                    forAll(hb,i)
                    {
                        const scalar w = k*(va/vb)*base.V()[i];
                        eqn.diag()[i] -= w;
                        eqn.source()[i] -= w*(ea/va);
                    }
                }
            }
        #};
}
""".replace("COEFFICIENT",repr(coeff)).replace("ADDED",added)


def auxiliary_W(cfg,power):
    fit = cfg["auxiliary"]
    lo,hi = fit["range_W"]
    if not lo<=power<=hi:
        raise ValueError("Outside auxiliary power support")
    a,b,c = fit["coefficients"]
    watts = a+power*(b+c*power)
    if not np.isfinite(watts) or watts<=0:
        raise ValueError("Invalid electrical residual")
    return watts


def extra_sources(case,cfg,data):
    from thermal_twin.verification import edit
    effects = cfg.get("effects",{})
    resistance = effects.get("contact_m2K_W",0)
    if resistance:
        # Matching full layer definitions describe the same series path on either side.
        for i in ("1","2"):
            for r,b in (("CPU"+i,"SinkBase"+i),("SinkBase"+i,"CPU"+i)):
                prefix = r+"_to_"+b+" { type compressible::turbulentTemperatureRadCoupledMixed;"
                edit(case/"0"/r/"T",prefix,prefix+f" thicknessLayers ({resistance}); kappaLayers (1);")
    if "auxiliary" not in cfg:
        return ""
    data["aux_electrical_W"] = auxiliary_W(cfg,data["P_W"])
    watts = data["aux_electrical_W"]*effects["air_heat_fraction"]/9
    if cfg["aux_distribution"]=="forward_flow":
        data["aux_air_W"] = watts
        return ""
    xy,_ = m0_report.geometry(case,"Air")
    volume = np.ptp(xy,axis=1).prod(axis=1).sum()*json.loads(mesh.CONFIG.read_text())["depth"]/1000
    data.update(aux_air_W=watts,air_volume_m3=volume)
    return f"""
auxiliaryHeat
{{
    type scalarSemiImplicitSource;
    selectionMode all;
    volumeMode specific;
    sources {{ h ({watts/volume} 0); }}
}}
"""


def energy(case,source,cfg,solve,n=160):
    from thermal_twin import cfd
    from thermal_twin.verification import edit
    for part in ("0","system","constant"):
        shutil.copytree(source/part,case/part)
    data = json.loads((source/"inputs.json").read_text())["inputs"]
    if "split" in cfg:
        distribute(data,share(cfg["split"],data["P_W"]))
    thermal = dict(cfg,iterations=n,write_interval=n//2)
    m0.render(case,thermal,data)
    extra = extra_sources(case,cfg,data)
    if "eta_Q" in cfg.get("effects",{}):
        data["Q_m3_h"] /= cfg["effects"]["eta_Q"]
    cfd.save(case/"inputs.json",dict(config=thermal,inputs=data))
    for field in ("p","p_rgh","phi","U","k","omega","nut","alphat"):
        shutil.copyfile(source/str(cfg["iterations"])/"Air"/field,case/"0/Air"/field)
    edit(case/"system/Air/fvSolution","frozenFlow false","frozenFlow true")
    added = weighted_heat(data["aux_air_W"]) if cfg.get("aux_distribution")=="forward_flow" else ""
    for r in ("Air","SinkBase1","SinkBase2"):
        m0.dictionary(case/"system"/r/"fvOptions",exchange(cfg,added)+(extra if r=="Air" else ""))
    solve(case,thermal)


def zone_cells(case,name):
    text = (case/"constant/Air/polyMesh/cellZones").read_text()
    n,raw = re.search(r"\b"+name+r"\s*\{[^}]*List<label>\s*(\d+)\s*\(([^)]*)\)",text).groups()
    cells = np.fromstring(raw,dtype=int,sep=" ")
    if len(cells)!=int(n) or len(np.unique(cells))!=len(cells) or not len(cells):
        raise ValueError(f"Bad zone labels for {name}")
    return cells


def transfer(H,ta,tb,va,vb):
    """Integrate both source fields independently using actual cell volumes."""
    return (H*(np.average(tb,weights=vb)-ta) @ va,
            H*va.sum()/vb.sum()*(np.average(ta,weights=va)-tb) @ vb)


def audit_exchange(case,source,meta):
    cfg = meta["config"]
    last = case/str(cfg["iterations"])
    spec = json.loads(mesh.CONFIG.read_text())
    def volumes(r):
        return np.ptp(m0_report.geometry(case,r)[0],axis=1).prod(axis=1)*spec["depth"]/1000
    air = volumes("Air")
    ta = m0_report.read_value(last/"Air/T")
    ux = m0_report.read_value(last/"Air/U",vector=True)[:,0]
    log = (source/"solver.log").read_text()
    balance = meta["regional_imbalance_W"]
    meta["fin_exchange"] = {}
    for i in ("1","2"):
        zone,base = "FinZone"+i,"SinkBase"+i
        ix = zone_cells(case,zone)
        va,vb = air[ix],volumes(base)
        count,v = re.search(r"Source: drag"+i+r"\s+State: active\s+- selecting [^\n]+\s+- selected (\d+) cell\(s\) with volume (\S+)",log).groups()
        if int(count)!=len(ix) or not np.isclose(float(v),va.sum(),rtol=1e-9,atol=0):
            raise ValueError("Inconsistent drag and heat exchange zones")
        tb = m0_report.read_value(last/base/"T")
        qa,qb = transfer(cfg["fin"]["H_W_m3K"],ta[ix],tb,va,vb)
        if abs(qa+qb)>1e-8:
            raise ValueError("Unpaired exchange")
        meta["fin_exchange"][zone] = dict(air_W=qa,base_W=qb,volume_m3=va.sum(),
            mean_Ux_m_s=np.average(ux[ix],weights=va),mean_air_C=np.average(ta[ix],weights=va)-273.15,
            mean_base_C=np.average(tb,weights=vb)-273.15,base_span_K=np.ptp(tb),
            inferred_from_base_walls_W=balance[base])
        balance[base] += qb
        balance["Air"] += qa


def execute(folder,job):
    from thermal_twin import cfd
    cfg = job["configuration"]
    case = folder/"case"
    point = job["inputs"].copy()
    point["Q_m3_h"] *= cfg.get("effects",{}).get("eta_Q",1)
    source = flow(folder.parents[1]/"flows",cfg,point)
    cfd.save(folder/"flow.json",dict(id=source.name))
    energy(case,source,cfg,cfd.solve)
    meta = m0_report.report(case,folder,batch=True)
    audit_exchange(case,source,meta)
    n = cfg["iterations"]
    hist = m0_report.history(source,n)
    hist.to_csv(folder/"flow_history.csv",index=False)
    active = hist[["Ux_initial","Uy_initial","p_rgh_initial","k_initial","omega_initial"]]
    heat = m0_report.history(case,meta["config"]["iterations"])
    meta["final_initial_residuals"].update(active.iloc[-1].to_dict())
    meta["last100_residual"] = float(max(active.tail(100).max().max(),heat.h_initial.tail(100).max()))
    patches = m0_report.geometry(case,"Air")[1]
    prev = source/str(n-cfg["write_interval"])/"Air/p"
    def pressure(patch):
        area = patches[patch][1]
        return np.average(np.broadcast_to(m0_report.read_value(prev,patch),area.shape),weights=area)
    dp = meta["results"]["dp_Pa"]
    meta["dp_drift_Pa"] = abs(pressure("inlet")-pressure("outlet")-dp)
    old = case/str(meta["config"]["iterations"]-meta["config"]["write_interval"])/"Air"
    prior = m0_report.transport(old,patches,meta["inputs"],cfg["air"])
    meta["outlet_drift_K"] = abs(prior["outlet_C"]-meta["results"]["outlet_C"])
    meta["flow_steps"] = n
    meta["flow_s"] = float((source/"runtime_s").read_text())
    meta["energy_s"] = meta["solver_wall_s"]
    meta["solver_wall_s"] += meta["flow_s"]
    return meta


def share(split,power):
    if split["kind"] in ("M2","M3"):
        lo,hi = split["range_W"]
        if not lo<=power<=hi:
            raise ValueError("Outside screened power support")
    if split["kind"]=="M3":
        a = split["offset"]+split["per_W"]*power
    elif split["kind"] in ("M2","measured_split"):
        a = split["alpha"]
    else:
        raise ValueError("Unknown split")
    if type(a) not in (int,float) or not 0<a<1:
        raise ValueError("Expected 0 < CPU1 share < 1")
    return a


def distribute(data,alpha):
    """Update only active energy sources. The constant-property flow is independent of h."""
    data.pop("P_cpu_W")
    data["alpha"] = alpha
    data["socket_W"] = {r:data["P_server_W"]*f for r,f in (("CPU1",alpha),("CPU2",1-alpha))}
    data["source_W_m3"] = {r:w/data["volume_m3"][r] for r,w in data["socket_W"].items()}
