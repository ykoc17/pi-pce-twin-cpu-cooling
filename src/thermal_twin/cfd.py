"""One immutable OpenCFD job. All paths relative to the repository root."""
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import traceback
import uuid

from thermal_twin import mesh, mesh_checks, m0, m1, m0_report, setpoint

ROOT = Path("runs/cfd/pipeline")
MAPPING = Path("results/setpoint/model.json")
SOLVER = "chtMultiRegionSimpleFoam"
MODELS = {"M0": m0, "M1": m1, "M2": m1, "M3": m1, "measured_split": m1}
VARIANTS = Path("configs/cfd/physical_variants.json")
MODELS.update(dict.fromkeys(("M4","M4b","M5","M6","M7"),m1))
PARTITIONS = ("development","diagnostic","train","test")


def digest(value):
    if not isinstance(value,bytes):
        value = json.dumps(value,sort_keys=True,allow_nan=False).encode()
    return hashlib.sha256(value).hexdigest()


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
    tmp.replace(path)


@contextmanager
def lock(directory):
    directory.mkdir(exist_ok=True,parents=True)
    with (directory/".lock").open("a") as stream:
        fcntl.flock(stream,fcntl.LOCK_EX)
        yield


def number(name,x,lo,hi):
    if type(x) not in (int,float) or not math.isfinite(x) or not lo <= x <= hi:
        raise ValueError(f"{name} must be a number in [{lo}, {hi}]")
    return float(x)


def point(P_W,T_inlet_C,*,S_fraction=None,Q_m3_h=None):
    if (S_fraction is None)==(Q_m3_h is None):
        raise ValueError("Supply exactly one of S_fraction and Q_m3_h")
    data = dict(P_W=number("P_W",P_W,0,1800),T_inlet_C=number("T_inlet_C",T_inlet_C,0,60))
    if not data["P_W"]:
        raise ValueError("M0 relative heat balance requires positive CPU power")
    if S_fraction is not None:
        data["S_fraction"] = number("S_fraction",S_fraction,0,1)
        Q_m3_h = float(setpoint.airflow_m3_h(data["S_fraction"],MAPPING))
    data["Q_m3_h"] = number("Q_m3_h",Q_m3_h,1,1000)
    return data


def configuration(variant="M0",mesh_level="coarse",physical=None,solver=None):
    if variant not in MODELS or mesh_level not in json.loads(mesh.CONFIG.read_text())["levels"]:
        raise ValueError("Unsupported variant or mesh level")
    model = MODELS[variant]
    cfg = json.loads(model.CONFIG.read_text())
    cfg.pop("observation_id")
    cfg.update(level=mesh_level,timeout_s=3600,pressure_tolerance=1e-8,
               field_tolerance=1e-11,relative_tolerance=0.01)
    if model is m1:
        cfg["iterations"] = {"coarse":1200,"medium":1800,"fine":3600}[mesh_level]
    if variant in ("M2","M3"):
        artifact = m1.SPLIT.read_bytes()
        fit = json.loads(artifact)
        cfg["split"] = dict(kind=variant,range_W=fit["range_W"],**fit[variant],
                            fit_sha256=digest(artifact))
    if variant=="measured_split":
        cfg["split"] = dict(kind=variant,alpha=None)
    if variant in ("M4","M4b","M5","M6","M7"):
        cfg["effects"] = json.loads(VARIANTS.read_text())[variant]
        if "air_heat_fraction" in cfg["effects"]:
            cfg["aux_distribution"] = "uniform" if variant=="M4" else "forward_flow"
            cfg["auxiliary"] = json.loads(Path("configs/cfd/auxiliary.json").read_text())
    for group,updates in (("physical",physical),("solver",solver)):
        if updates is None:
            continue
        allowed = {"iterations","write_interval","timeout_s","pressure_tolerance","field_tolerance","relative_tolerance"} if group=="solver" else {
            "air","CPU","SinkBase","intensity","length_over_Dh"}
        if group=="physical" and model is m1:
            allowed.add("fin")
            if "effects" in cfg:
                allowed.add("effects")
            if variant=="measured_split":
                allowed.add("measured_alpha")
        if not isinstance(updates,dict) or updates.keys()-allowed:
            raise ValueError(f"Unknown {group} parameters")
        for key,val in updates.items():
            if key=="measured_alpha":
                cfg["split"]["alpha"] = number(key,val,0,1)
                continue
            if isinstance(cfg[key],dict):
                if not isinstance(val,dict) or val.keys()-cfg[key].keys():
                    raise ValueError(f"Unknown {key} properties")
                cfg[key].update(val)
            else:
                cfg[key] = val
    for key in ("iterations","write_interval","timeout_s"):
        if type(cfg[key]) is not int or cfg[key]<1:
            raise ValueError(f"Invalid {key}")
    for key in ("pressure_tolerance","field_tolerance"):
        number(key,cfg[key],1e-15,0.01)
    number("relative_tolerance",cfg["relative_tolerance"],0,0.99)
    for region in ("air","CPU","SinkBase"):
        for key,val in cfg[region].items():
            number(key,val,1e-12,1e6)
    for key in ("intensity","length_over_Dh"):
        number(key,cfg[key],1e-6,1)
    model.validate(cfg)
    return cfg


def version():
    info = subprocess.check_output([SOLVER,"-help"],text=True,stderr=subprocess.STDOUT)
    if "OpenFOAM-2512" not in info:
        raise ValueError("Expected OpenCFD v2512")
    return info[info.index("Using:"):].strip()


def identity(data,variant,cfg):
    spec = json.loads(mesh.CONFIG.read_text())
    cad = {p.name:digest(p.read_bytes()) for p in Path("geometry").glob("HEATWISE*")
           if p.suffix in (".step",".FCStd")}
    code = {p.name:digest(p.read_bytes()) for p in map(Path,[
        __file__, m0.__file__, MODELS[variant].__file__, mesh.__file__,mesh_checks.__file__,m0_report.__file__])}
    return dict(inputs=data,variant=variant,configuration=cfg,mesh_id=digest([spec,cad,cfg["level"]]),
                mesh_spec=spec,cad_sha256=cad,code_sha256=code,solver=SOLVER,solver_version=version(),
                mapping_sha256=digest(MAPPING.read_bytes()) if "S_fraction" in data else None)


def solve(case,cfg):
    start = time.perf_counter()
    env = dict(os.environ,PWD=str(case.resolve()),OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
    log = case/"solver.log"
    with log.open("w") as stream, subprocess.Popen([SOLVER],cwd=case,env=env,
            stdout=stream,stderr=subprocess.STDOUT) as proc:
        try:
            while proc.poll() is None:
                try:
                    remaining = cfg["timeout_s"]-(time.perf_counter()-start)
                    proc.wait(timeout=max(0,min(5,remaining)))
                except subprocess.TimeoutExpired:
                    text = log.read_text(errors="replace")
                    steps = re.findall("^Time = (\\d+)",text,re.M)
                    residuals = re.findall(r"Solving for (\w+), Initial residual = ([^,]+),",text)
                    save(case/"progress.json",dict(iteration=int(steps[-1]) if steps else 0,
                                                    residuals=dict(residuals[-6:])))
                    if time.perf_counter()-start > cfg["timeout_s"]:
                        raise TimeoutError("Solver time limit exceeded")
            if proc.returncode:
                raise RuntimeError(f"Solver exited {proc.returncode}, see solver.log")
        finally:
            if proc.poll() is None:
                proc.kill()
    (case/"runtime_s").write_text(str(time.perf_counter()-start))


def reconcile(partition, root=ROOT):
    """Mark abandoned jobs without touching workers still holding their locks."""
    if partition not in PARTITIONS:
        raise ValueError("Unknown partition")
    for path in (Path(root)/partition).glob("*/*/run.json"):
        with (path.parent.parent/".lock").open("a") as stream:
            try:
                fcntl.flock(stream,fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                continue
            record = json.loads(path.read_text())
            if record["status"]=="running":
                record.update(status="interrupted",error="Worker lost before final status")
                timing = path.parent/"case/runtime_s"
                if timing.exists():
                    record["solver_wall_s"] = float(timing.read_text())
                save(path,record)


def matching_solution(folder,job):
    """Reuse after a Python-only revision if every solver input is byte-identical."""
    case = folder/"case"
    for manifest in folder.parent.parent.glob("*/*/run.json"):
        rec = json.loads(manifest.read_text())
        prior = rec["job"]
        if rec["status"] not in ("success","interrupted"):
            continue
        if any(prior[k]!=job[k] for k in ("inputs","variant","solver","solver_version",
                                           "mapping_sha256","mesh_id")):
            continue
        old = manifest.parent/"case"
        final = str(job["configuration"]["iterations"])
        if not all((old/f).exists() for f in (final,"runtime_s","solver.log","postProcessing")):
            continue

        if not (old/"solver.log").read_text().strip().endswith("End"):
            continue

        def files(root):
            return {f.relative_to(root):digest(f.read_bytes()) for sub in ("0","constant","system")
                    for f in (root/sub).rglob("*") if f.is_file()}

        if files(case)!=files(old):
            continue
        for name in (final,"postProcessing"):
            shutil.copytree(old/name,case/name,dirs_exist_ok=True)
        for name in ("solver.log","runtime_s"):
            shutil.copyfile(old/name,case/name)
        save(folder/"reuse.json",dict(source_run_id=rec["run_id"],source_hash=rec["config_hash"]))
        return True
    return False


def execute(folder,job):
    case = folder/"case"
    model = MODELS[job["variant"]]
    if model is m1:
        return m1.execute(folder,job)
    model.prepare(case,job["configuration"],job["inputs"])
    if not matching_solution(folder,job):
        solve(case,job["configuration"])
    meta = m0_report.report(case,folder,batch=True)
    save(case/"progress.json",dict(iteration=job["configuration"]["iterations"],
                                   residuals=meta["final_initial_residuals"]))
    return meta


def run(*,P_W,T_inlet_C,S_fraction=None,Q_m3_h=None,variant="M0",mesh_level="coarse",
        physical=None,solver=None,partition="diagnostic",root=ROOT):
    if partition not in PARTITIONS:
        raise ValueError("Unknown partition")
    cfg = configuration(variant,mesh_level,physical,solver)
    data = point(P_W,T_inlet_C,S_fraction=S_fraction,Q_m3_h=Q_m3_h)
    if Q_m3_h is not None and partition!="diagnostic":
        raise ValueError("Direct flow is diagnostic only")
    if variant=="measured_split" and partition not in ("diagnostic","development"):
        raise ValueError("Measured splits are restricted to diagnostics")
    if "split" in cfg:
        m1.share(cfg["split"],data["P_W"])
    if "auxiliary" in cfg:
        m1.auxiliary_W(cfg,data["P_W"])
    job = identity(data,variant,cfg)
    key = digest(job)
    directory = Path(root)/partition/key
    with lock(directory):
        for path in directory.glob("*/run.json"):
            prior = json.loads(path.read_text())
            if prior["status"]=="success":
                if prior["job"]!=job or prior["config_hash"]!=key:
                    raise ValueError("Invalid cache metadata")
                if all((path.parent/f).is_file() for f in ("summary.json","case/solver.log","case/history.csv")):
                    return prior
            if prior["status"]=="running":
                prior.update(status="interrupted",error="Worker lost before final status")
                save(path,prior)
        uid = uuid.uuid4().hex
        folder = directory/uid
        folder.mkdir()
        path = folder/"run.json"
        rec = dict(run_id=uid,config_hash=key,partition=partition,job=job,status="running",
                   started_utc=datetime.now(timezone.utc).isoformat(),quality={},runtime_s=None)
        save(path,rec)
        start = time.perf_counter()
        try:
            summary = execute(folder,job)
            save(folder/"summary.json",summary)
            if (folder/"reuse.json").exists():
                rec["reused_solution"] = json.loads((folder/"reuse.json").read_text())
            rec["quality"] = {k:bool(v) for k,v in m0_report.quality(summary).items()}
            inputs = summary["inputs"]
            rec["outputs"] = {**summary["temperatures"],**summary["results"],
                              "u_inlet_m_s":inputs["velocity_m_s"],
                              "Q_server_m3_h":inputs["Q_server_m3_h"],
                              "CPU1_W":summary["integrated_sources_W"]["CPU1"],
                              "CPU2_W":summary["integrated_sources_W"]["CPU2"],
                              "Re":inputs["Re"],
                              "non_throttling_validity":"unverified",
                              "prescribed_power_scenario":cfg.get("split",{}).get("kind","equal_fixed"),
                              "solver_wall_s":summary["solver_wall_s"]}
            m0_report.check_balance(summary)
            rec["status"] = "success"
        except BaseException as exc:
            rec.update(status="failed",error=f"{type(exc).__name__}: {exc}")
            (folder/"failure.log").write_text(traceback.format_exc())
            if not isinstance(exc,Exception):
                raise
        finally:
            rec["runtime_s"] = time.perf_counter()-start
            save(path,rec)
        return rec
