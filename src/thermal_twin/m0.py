"""Steady, forced-convection M0. Run from repository root with OpenCFD v2512."""
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from thermal_twin import mesh, mesh_checks, setpoint

CONFIG = Path("configs/cfd/M0.json")
RUNS = Path("runs/cfd/M0")
OUT = Path("results/M0")


def inputs(cfg, grid):
    frame = setpoint.load_development().set_index("observation_id")
    row = frame.loc[cfg["observation_id"]]
    power, inlet, s = map(float, row[setpoint.X])
    flow = float(setpoint.airflow_m3_h(s))
    return dict(physical_inputs(power, inlet, flow, grid), case_id=int(row.case_id), S=s)


def physical_inputs(power, inlet, flow, grid):
    """Nine-server total power (W), inlet (C) and total tunnel flow (m³/h)."""
    area = grid["openings_m2"]["inlet"]
    velocity = flow/(9*3600*area)
    volumes = {r: grid["regions"][r]["volume_m3"] for r in ("CPU1","CPU2")}
    sources = {r: power/18/v for r,v in volumes.items()}
    return dict(P_W=power, T_inlet_C=inlet, T_K=inlet+273.15,
                Q_m3_h=flow, Q_server_m3_h=flow/9, inlet_m2=area, velocity_m_s=velocity,
                P_server_W=power/9, P_cpu_W=power/18, volume_m3=volumes, source_W_m3=sources)


def dictionary(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(mesh.foam(path.name,body))


def thermo(prop, fluid):
    transport = f"mu {prop['mu']}; Pr {prop['Pr']};" if fluid else f"kappa {prop['kappa']};"
    return f"""
thermoType
{{
    type {"heRhoThermo" if fluid else "heSolidThermo"};
    mixture pureMixture;
    transport {"const" if fluid else "constIso"};
    thermo hConst;
    equationOfState rhoConst;
    specie specie;
    energy sensibleEnthalpy;
}}
mixture
{{
    specie {{ molWeight {28.966 if fluid else 27}; }}
    equationOfState {{ rho {prop['rho']}; }}
    thermodynamics {{ Cp {prop['Cp']}; Hf 0; }}
    transport {{ {transport} }}
}}
"""


def fields(case, region, data):
    fluid = region=="Air"
    boundary = (case/"constant"/region/"polyMesh/boundary").read_text()
    patches = re.findall(r"^\s+(\w+)\s*\{\s*type\s+",boundary,re.M)
    fixed = "fixedValue; value $internalField"
    calc = "calculated; value $internalField"
    zero = "zeroGradient"
    pressure = "fixedFluxPressure; value $internalField"
    specs = {"T": ("0 0 0 1",data["T_K"],fixed,zero,zero)}
    specs["p"] = ("1 -1 -2 0",0,calc,calc,calc)
    if fluid:
        specs.update({
            "U": ("0 1 -1 0",f"({data['velocity_m_s']} 0 0)",fixed,zero,"noSlip"),
            "p_rgh": ("1 -1 -2 0",0,pressure,fixed,pressure),
            "k": ("0 2 -2 0",data["k_m2_s2"],fixed,zero,"fixedValue; value uniform 0"),
            "omega": ("0 0 -1 0",data["omega_s_inv"],fixed,zero,"omegaWallFunction; value $internalField"),
            "nut": ("0 2 -1 0",0,calc,calc,"nutLowReWallFunction; value uniform 0"),
            "alphat": ("1 -1 -1 0",0,calc,calc,"compressible::alphatWallFunction; Prt 0.85; value uniform 0")
        })
    for name,(dims,val,inlet,outlet,wall) in specs.items():
        kind = "volVectorField" if name=="U" else "volScalarField"
        body = f"dimensions [{dims} 0 0 0];\ninternalField uniform {val};\nboundaryField\n{{\n"
        for patch in patches:
            bc = {"frontBack":"empty","inlet":inlet,"outlet":outlet}.get(patch,wall)
            if name=="T" and "_to_" in patch:
                method = "fluidThermo" if fluid else "solidThermo"
                bc = ("compressible::turbulentTemperatureRadCoupledMixed; Tnbr T; "
                      f"qr none; qrNbr none; kappaMethod {method}; useImplicit true; value $internalField")
            body += f"    {patch} {{ type {bc}; }}\n"
        (case/"0"/region/name).write_text(mesh.foam(name,body+"}").replace("class dictionary","class "+kind))


SCHEMES = """
ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; }
divSchemes
{
    default Gauss linear;
    div(phi,U) bounded Gauss upwind;
    div(phi,k) bounded Gauss upwind;
    div(phi,omega) bounded Gauss upwind;
    div(phi,h) Gauss upwind;
    div(phi,K) Gauss upwind;
}
laplacianSchemes { default Gauss linear orthogonal; }
interpolationSchemes { default linear; }
snGradSchemes { default orthogonal; }
wallDist { method meshWave; }
fluxRequired { default no; p_rgh; }
"""
SOLUTION = """
solvers
{
    p_rgh
    {
        solver GAMG;
        smoother GaussSeidel;
        tolerance 1e-8; maxIter 30;
        relTol 0.01;
    }
    "(U|k|omega|rho|h.*)"
    {
        solver PBiCGStab;
        preconditioner DILU;
        tolerance 1e-11;
        relTol 0.01;
    }
}
SIMPLE { momentumPredictor true; nNonOrthogonalCorrectors 0; frozenFlow false; }
relaxationFactors
{
    fields { p_rgh 0.3; rho 1; }
    equations { U 0.65; k 0.6; omega 0.6; h 1; }
}
"""


def render(case,cfg,data):
    sys = case/"system"
    const = case/"constant"
    dictionary(const/"g","dimensions [0 1 -2 0 0 0 0]; value (0 0 0);")
    (const/"g").write_text((const/"g").read_text().replace("class dictionary","class uniformDimensionedVectorField"))
    dictionary(const/"Air/turbulenceProperties","""simulationType RAS;
RAS { RASModel kOmegaSST; turbulence on; printCoeffs on; }""")
    dictionary(sys/"fvSolution","coupledEnergyField true;")
    functions = ""
    for r in mesh.REGIONS:
        prop = cfg["air" if r=="Air" else r[:-1]]
        dictionary(const/r/"thermophysicalProperties",thermo(prop,r=="Air"))
        dictionary(sys/r/"fvSchemes",SCHEMES)
        solution = (SOLUTION.replace("tolerance 1e-8;", f"tolerance {cfg.get('pressure_tolerance',1e-8)};".replace("e-0","e-"))
                    .replace("tolerance 1e-11;", f"tolerance {cfg.get('field_tolerance',1e-11)};")
                    .replace("relTol 0.01;", f"relTol {cfg.get('relative_tolerance',0.01)};"))
        dictionary(sys/r/"fvSolution",solution)
        fields(case,r,data)
        if r.startswith("CPU"):
            dictionary(sys/r/"fvOptions",f"""
cpuHeating
{{
    type scalarSemiImplicitSource;
    active true;
    selectionMode all;
    volumeMode specific;
    sources {{ h ({data['source_W_m3'][r]} 0); }}
}}""")
            for op in ("max","volAverage"):
                functions += f"""
    {r}_{op}
    {{
        type volFieldValue; libs (fieldFunctionObjects); region {r};
        regionType all; operation {op}; fields (T); writeFields false;
        writeControl timeStep; writeInterval 1; log false;
    }}"""
        functions += f"""
    flux_{r}
    {{
        type wallHeatFlux; libs (fieldFunctionObjects); region {r};
        executeControl writeTime; writeControl writeTime;
    }}"""
    dictionary(sys/"controlDict",f"""
application chtMultiRegionSimpleFoam;
startFrom startTime; startTime 0; stopAt endTime; endTime {cfg['iterations']}; deltaT 1;
writeControl timeStep; writeInterval {cfg['write_interval']}; purgeWrite 2;
writeFormat ascii; writePrecision 14; writeCompression off; runTimeModifiable false;
functions
{{
    yPlusAir
    {{
        type yPlus; libs (fieldFunctionObjects); region Air;
        executeControl writeTime; writeControl writeTime;
    }}
    {functions}
}}""")


def validate(cfg):
    # With implicit enthalpy coupling, keep a single linear h(T) in all regions.
    if any(cfg[r]["Cp"] != cfg["air"]["Cp"] for r in ("CPU","SinkBase")):
        raise ValueError("M0 requires common Cp for conservative enthalpy coupling")
    if cfg["iterations"] < 100 or cfg["iterations"] % cfg["write_interval"]:
        raise ValueError("Require 100 or more iterations and a final write")


def prepare(case,cfg,point=None):
    validate(cfg)
    spec = json.loads(mesh.CONFIG.read_text())
    factor = spec["levels"][cfg["level"]]
    areas = mesh_checks.inspect_cad(spec)
    mesh.generate(case,spec,factor)
    grid = mesh_checks.verify(case,spec,factor,areas)
    if point is None:
        data = inputs(cfg,grid)
    else:
        data = physical_inputs(point["P_W"],point["T_inlet_C"],point["Q_m3_h"],grid)
        data["S"] = point.get("S_fraction")
    width = spec["depth"]/1000
    height = data["inlet_m2"]/width
    dh = 2*width*height/(width+height)
    u = data["velocity_m_s"]
    k = 1.5*(cfg["intensity"]*u)**2
    data.update(Dh_m=dh, Re=cfg["air"]["rho"]*u*dh/cfg["air"]["mu"], k_m2_s2=k,
                omega_s_inv=math.sqrt(k)/(0.09**0.25*cfg["length_over_Dh"]*dh))
    render(case,cfg,data)
    (case/"inputs.json").write_text(json.dumps(dict(config=cfg,inputs=data),indent=2))


def main():
    cfg = json.loads(CONFIG.read_text())
    RUNS.mkdir(exist_ok=True,parents=True)
    case = Path(tempfile.mkdtemp(dir=RUNS))/"case"
    print(case,flush=True)
    prepare(case,cfg)
    start = time.perf_counter()
    with (case/"solver.log").open("w") as stream:
        subprocess.run(["chtMultiRegionSimpleFoam"],cwd=case,env={**os.environ,"PWD":str(case)},
                       stdout=stream,stderr=subprocess.STDOUT,check=True)
    (case/"runtime_s").write_text(str(time.perf_counter()-start))
    from thermal_twin.m0_report import report
    report(case,OUT)


if __name__=="__main__":
    main()
