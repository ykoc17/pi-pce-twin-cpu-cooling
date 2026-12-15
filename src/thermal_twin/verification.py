"""Numerical experiments on the steady M0 equations, without experimental targets."""
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

from thermal_twin import cfd, m0, setpoint

ROOT = Path("runs/cfd/verification")
OUT = Path("results/verification")
LOCK = Path("configs/cfd/M0_numerics_v1.json")
WINDOWS = ("ss_0008","ss_0012")


def operating(sid, changes=None):
    row = setpoint.load_development().set_index("observation_id").loc[sid]
    vals = dict(zip(("P_W","T_inlet_C","S_fraction"),map(float,row[setpoint.X])))
    return cfd.point(**(vals | (changes or {})))


def setup(name,sid,level,n,interval,changes=None,solver=None):
    case = ROOT/name
    cfg = cfd.configuration(mesh_level=level,solver=dict(iterations=n,write_interval=interval,**(solver or {})))
    start = time.perf_counter()
    m0.prepare(case,cfg,operating(sid,changes))
    cfd.save(case/"study.json",dict(window=sid,preparation_s=time.perf_counter()-start,
                                    mapping=cfd.digest(cfd.MAPPING.read_bytes()),version=cfd.version()))
    return case


def edit(path,old,new):
    s = path.read_text()
    if old not in s:
        raise ValueError(f"{path} missing {old}")
    path.write_text(s.replace(old,new))


def timed(case):
    env = dict(os.environ,PWD=str(case.resolve()),OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
    with (case/"solver.log").open("x") as stream:
        subprocess.run(["/usr/bin/time","-f","%e %U %S %M","-o","usage",cfd.SOLVER],
                       cwd=case,env=env,stdout=stream,stderr=subprocess.STDOUT,check=True)
    wall,user,system,rss = map(float,(case/"usage").read_text().split())
    (case/"runtime_s").write_text(str(wall))
    return dict(wall_s=wall,cpu_s=user+system,rss_MiB=rss/1024)


def flow(sid,level,n):
    # For constant rho and mu, zero gravity and no radiation, flow is independent of h.
    case = setup(f"{sid}_{level}_flow",sid,level,n,200)
    edit(case/"system/Air/fvSolution",'    "(U|k|omega|rho|h.*)"',
         '    h { solver PBiCGStab; preconditioner DILU; tolerance 2; relTol 0; }\n    "(U|k|omega|rho)"')
    return timed(case)


def load(path):
    return json.loads(path.read_text())


def check_freeze(sid=None):
    """Refuse to mix a changed baseline with the reviewed numerical campaign."""
    frozen = load(LOCK)
    for path,key in ((m0.CONFIG,"model"),(cfd.mesh.CONFIG,"mesh"),(cfd.MAPPING,"mapping")):
        if cfd.digest(path.read_bytes())!=frozen[key+"_sha256"]:
            raise ValueError(f"{path} changed. Reverify with a new study ID.")
    if sid is None:
        return
    for phase,suffix in (("flow","_flow"),("thermal","")):
        case = ROOT/(sid+"_medium"+suffix)
        cfg = load(case/"inputs.json")["config"]
        for field,key in (("iterations","iterations"),("write_interval","interval")):
            if cfg[field]!=frozen[f"{'heat' if phase=='thermal' else 'flow'}_{key}"]:
                raise ValueError(f"{case} has changed time controls")
        for path,sha in frozen[phase+"_system_sha256"].items():
            if cfd.digest((case/"system"/path).read_bytes())!=sha:
                raise ValueError(f"Unverified change in {case}/system/{path}")


def baseline(sid):
    rec = load(Path("results/cfd_pipeline/manifest.json"))[sid]
    base = cfd.ROOT/"development"
    if "reused_solution" in rec:
        source = rec["reused_solution"]
        original = base/source["source_hash"]/source["source_run_id"]/"case"
        if (original/"1000").exists():
            return original
    return ROOT/(sid+"_coarse")


def prepare_baseline(sid):
    target = baseline(sid)
    if not (target/"runtime_s").exists():
        timed(setup(target.name,sid,"coarse",1200,200))


def clone(source,case,n,interval,changes=None,sid=None,solver=None):
    """Reuse only verified mesh files, then re-render the unmodified M0 template."""
    start = time.perf_counter()
    case.mkdir()
    for part in ("constant","system","0"):
        shutil.copytree(source/part,case/part)
    info = load(source/"inputs.json")
    cfg = cfd.configuration(mesh_level=info["config"]["level"],
                            solver=dict(iterations=n,write_interval=interval,**(solver or {})))
    data = info["inputs"]
    if changes:
        x = operating(sid,changes)
        v = data["volume_m3"]
        grid = dict(openings_m2=dict(inlet=data["inlet_m2"]),
                    regions={r:dict(volume_m3=vol) for r,vol in v.items()})
        updated = m0.physical_inputs(x["P_W"],x["T_inlet_C"],x["Q_m3_h"],grid)
        ratio = updated["velocity_m_s"]/data["velocity_m_s"]
        data.update(updated,S=x["S_fraction"],Re=data["Re"]*ratio,
                    k_m2_s2=data["k_m2_s2"]*ratio**2,omega_s_inv=data["omega_s_inv"]*ratio)
    m0.render(case,cfg,data)
    cfd.save(case/"inputs.json",dict(config=cfg,inputs=data))
    cfd.save(case/"study.json",dict(window=sid,source=str(source),preparation_s=time.perf_counter()-start,
                                    mapping=cfd.digest(cfd.MAPPING.read_bytes()),version=cfd.version()))
    return data


def condition(case,kind):
    sol = case/"system/Air/fvSolution"
    if kind=="relax":
        edit(sol,"U 0.65;","U 0.55;")
    if kind=="linearUpwind":
        edit(case/"system/Air/fvSchemes","div(phi,U) bounded Gauss upwind;",
             "div(phi,U) bounded Gauss linearUpwind grad(U);")
    if kind=="warm":
        # Change only the initial cell field, never the prescribed velocity.
        path = case/"0/Air/U"
        v = load(case/"inputs.json")["inputs"]["velocity_m_s"]
        edit(path,"value $internalField;",f"value uniform ({v} 0 0);")
        edit(path,f"internalField uniform ({v} 0 0);",f"internalField uniform ({v/2} 0 0);")


def thermal(source,name,sid,changes=None,kind="reference",n=120,solver=None,step=None):
    """Solve coupled fluid/solid energy only with an independently converged flow."""
    case = ROOT/name
    source_n = step or load(source/"inputs.json")["config"]["iterations"]
    data = clone(source,case,n,n//2,changes,sid,solver)
    assert data["velocity_m_s"]==load(source/"inputs.json")["inputs"]["velocity_m_s"]
    for field in ("p","p_rgh","phi","U","k","omega","nut","alphat"):
        shutil.copyfile(source/str(source_n)/"Air"/field,case/"0/Air"/field)
    edit(case/"system/Air/fvSolution","frozenFlow false","frozenFlow true")
    if kind=="blend":
        edit(case/"system/Air/fvSchemes","div(phi,h) Gauss upwind;",
             "div(phi,h) Gauss blended 0.5;")
    if kind=="thermal_scheme":
        edit(case/"system/Air/fvSchemes","div(phi,h) Gauss upwind;",
             "div(phi,h) Gauss limitedLinear 1;")
    return timed(case)


def staged(name,sid,kind="reference",n=1200,changes=None,solver=None,source=None):
    """Cold start the M0 flow, then solve heat transfer on its conservative face flux."""
    src = source or baseline(sid)
    flow_case = ROOT/(name+"_flow")
    case = ROOT/name
    if not (flow_case/"runtime_s").exists():
        clone(src,flow_case,n,min(n,200),changes,sid,solver)
        condition(flow_case,kind)
        edit(flow_case/"system/Air/fvSolution",'    "(U|k|omega|rho|h.*)"',
             '    h { solver PBiCGStab; preconditioner DILU; tolerance 2; relTol 0; }\n    "(U|k|omega|rho)"')
        timed(flow_case)
    if not (case/"runtime_s").exists():
        thermal(flow_case,name,sid,kind=kind,solver=solver)
    return case


def sensitivity():
    sid = WINDOWS[0]
    for s in WINDOWS:
        source = baseline(s)
        d = operating(s)
        for tag,changes in (("plus_P",dict(P_W=d["P_W"]*1.1)),
                            ("plus_T",dict(T_inlet_C=d["T_inlet_C"]+3))):
            name = s+"_"+tag
            if not (ROOT/name/"runtime_s").exists():
                thermal(source,name,s,changes)
        staged(s+"_plus_S",s,changes=dict(S_fraction=d["S_fraction"]+(.01 if s==sid else .03)))
    for kind in ("reference","warm","relax","tight","short","extended","linearUpwind","thermal_scheme"):
        n = {"short":400,"extended":1600}.get(kind,1200)
        solver = (dict(field_tolerance=1e-12,pressure_tolerance=1e-9,relative_tolerance=.001)
                  if kind=="tight" else None)
        staged(kind,sid,kind,n,solver=solver)


def usage(case):
    wall,user,system,rss = map(float,(case/"usage").read_text().split())
    return dict(wall_s=wall,cpu_s=user+system,rss_MiB=rss/1024)


def medium_scheme():
    sid = WINDOWS[0]
    source = ROOT/(sid+"_medium_flow")
    staged("medium_linearUpwind",sid,kind="linearUpwind",n=1800,source=source)
    if not (ROOT/"medium_thermal_scheme/runtime_s").exists():
        thermal(source,"medium_thermal_scheme",sid,kind="thermal_scheme")


def blend_check():
    for level in ("coarse","medium"):
        name = level+"_blend"
        src = ROOT/("reference_flow" if level=="coarse" else WINDOWS[0]+"_medium_flow")
        if not (ROOT/name/"runtime_s").exists():
            thermal(src,name,WINDOWS[0],kind="blend")


def benchmark():
    """Repeat an identical cold-start coarse solve per worker, bypassing cache."""
    records = []
    for workers in (1,2,4):
        available = int(re.search(r"MemAvailable:\s+(\d+)",Path("/proc/meminfo").read_text())[1])/1024
        if available < 1024+workers*max(1024,2*max((r["rss_MiB"] for r in records),default=0)):
            break
        names = [f"bench_{workers}_{j}" for j in range(workers)]
        if any((ROOT/n).exists() or (ROOT/(n+"_flow")).exists() for n in names):
            raise FileExistsError("Use a fresh benchmark directory for timings")
        start = time.perf_counter()
        with ThreadPoolExecutor(workers) as pool:
            cases = list(pool.map(lambda name: staged(name,WINDOWS[0]),names))
        elapsed = time.perf_counter()-start
        for case in cases:
            a,b = usage(ROOT/(case.name+"_flow")),usage(case)
            records.append(dict(name=case.name,workers=workers,elapsed_s=elapsed,
                                available_MiB=available,cpu_s=a["cpu_s"]+b["cpu_s"],
                                wall_s=a["wall_s"]+b["wall_s"],rss_MiB=max(a["rss_MiB"],b["rss_MiB"])))
        cfd.save(ROOT/"benchmark.json",records)
        print(workers,elapsed,flush=True)


def finish_grid(level,sid):
    name = f"{sid}_{level}"
    source = ROOT/(name+"_flow")
    case = ROOT/name
    if not (source/"runtime_s").exists():
        if source.exists():
            raise RuntimeError(f"Check unfinished flow solve in {source}")
        flow(sid,level,{"medium":1800,"fine":2600}[level])
    if not (case/"runtime_s").exists():
        thermal(source,name,sid)


def extend_fine(sid):
    """Continue the 2600-step flow from its final values in an isolated case."""
    name = sid+"_fine_extended"
    source = ROOT/(sid+"_fine_flow")
    case = ROOT/(name+"_flow")
    if not (case/"runtime_s").exists():
        clone(source,case,1200,200,sid=sid)
        shutil.copyfile(source/"system/Air/fvSolution",case/"system/Air/fvSolution")
        for field in ("p","p_rgh","phi","U","k","omega","nut","alphat"):
            shutil.copyfile(source/"2600/Air"/field,case/"0/Air"/field)
        timed(case)
    if not (ROOT/name/"runtime_s").exists():
        thermal(case,name,sid)


def checkpoint(sid,level):
    """Repeat the energy solve on the preceding flow snapshot to measure drift."""
    name = f"{sid}_{level}_previous"
    flow_tag = level if level=="medium" else "fine_extended"
    src = ROOT/f"{sid}_{flow_tag}_flow"
    if not (ROOT/name/"runtime_s").exists():
        thermal(src,name,sid,step=load(src/"inputs.json")["config"]["iterations"]-200)


def study():
    check_freeze()
    ROOT.mkdir(exist_ok=True,parents=True)
    for sid in WINDOWS:
        prepare_baseline(sid)
    for level in ("medium","fine"):
        for sid in WINDOWS:
            finish_grid(level,sid)
    if not (ROOT/"split_check/runtime_s").exists():
        thermal(baseline(WINDOWS[0]),"split_check",WINDOWS[0])
    for sid in WINDOWS:
        check_freeze(sid)
        extend_fine(sid)
        checkpoint(sid,"medium")
        checkpoint(sid,"fine")
    sensitivity()
    medium_scheme()
    blend_check()
    if not (ROOT/"benchmark.json").exists():
        benchmark()


if __name__=="__main__":
    study()
