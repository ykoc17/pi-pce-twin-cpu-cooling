"""Grading workflow. All computation runs inside an isolated study."""
import argparse
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import time

import workspace

ROOT = workspace.ROOT
VERSION = "M1-A-cubic-v1"
DATA = Path("data/synthetic/M1-v1-sequential")
ALL = Path("results/22_experimental_validation") / VERSION / "all-cases"
STAGES = ("raw", "mesh", "numerics", "physics", "calibration", "case4", "design",
          "training", "fit", "test", "analysis", "check")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs():
    files = [ROOT / "requirements-linux-lock.txt", ROOT / "reproduce.sh"]
    for folder in ("configs", "src/thermal_twin", "scripts", "geometry", "data/raw"):
        files.extend(p for p in (ROOT/folder).rglob("*") if p.is_file()
                     and "__pycache__" not in p.parts and ":" not in p.name)
    return {str(p.relative_to(ROOT)): digest(p) for p in sorted(files)}


def run(*args):
    print("  +", *args, flush=True)
    subprocess.run([sys.executable, "-u", *args], check=True)


def modules(*names):
    for name in names:
        run("-m", "thermal_twin."+name.split()[0], *name.split()[1:])


def restore(*paths):
    for path in map(Path, paths):
        print("  checkpoint:", path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if (ROOT/path).is_dir():
            shutil.copytree(ROOT/path, path, dirs_exist_ok=True)
        else:
            shutil.copyfile(ROOT/path, path)


def stage(name, live):
    if name == "raw":
        run("-m", "thermal_twin", "inspect")
        run("-m", "thermal_twin", "audit")
        run("-m", "thermal_twin", "preprocess")
        run("scripts/review_preprocessing.py")
        modules("experimental", "airflow", "relationships", "setpoint", "workload")
        run("scripts/fan_signal_audit.py")
    elif name == "mesh":
        if live:
            modules("mesh")
        else:
            restore("results/07_mesh")
    elif name == "numerics":
        if live:
            modules("m0", "cfd_batch --config configs/cfd/pipeline.json --dataset M0-smoke",
                    "cfd_review", "verification", "verification_report", "verification_plots")
        else:
            restore("results/08_M0", "results/09_cfd_pipeline", "results/10_verification")
    elif name == "physics":
        if live:
            modules("m1_study", "m1_report --checkpoints")
        else:
            restore("results/11_M1", "results/12_power_split/runs", "results/13_physical_variants")
        modules("power_split")
        if live:
            modules("split_study")
        modules("split_report", "auxiliary")
        if live:
            modules("physical_study", "physical_study --combined")
        if live:
            modules("physical_report")
    elif name == "calibration":
        if live:
            modules("calibration_runs", "calibration_verify")
        else:
            restore("results/14_calibration/runs", "results/14_calibration/alternative_contact.json")
            modules("calibration_report")
    elif name == "case4":
        if live:
            if not Path("configs/cfd/validation_v1.json").exists():
                modules("validation_v1 freeze")
            modules("validation_v1 primary", "validation_flow", "validation_report")
        else:
            restore("configs/cfd/validation_v1.json", "configs/cfd/validation_v1.sha256",
                    "results/15_cfd_validation")
            run("scripts/checkpoints.py", "case4")
    elif name == "design":
        if not live:
            restore(DATA/"freeze.json")
            run("scripts/checkpoints.py","design")
        elif not (DATA/"freeze.json").exists():
            modules("sampling_v1 freeze")
        modules("sampling_report design")
    elif name == "training":
        if live:
            modules("sampling_v1 pilot", "sampling_report pilot", "production A",
                    "production_release A", "production_report A")
        else:
            restore(DATA/"releases/A", "results/17_training_database/A")
    elif name == "fit":
        modules("pce_study A", "pce_report A", "pi_study A", "pi_report A",
                "sequential_review", "review_plots")
        run("scripts/reproduce_stage.py", "freeze", str(ROOT))
    elif name == "test":
        if not live:
            restore(DATA/"releases"/VERSION)
        run("scripts/reproduce_stage.py", "evaluate", str(ROOT))
    elif name == "analysis":
        if not live:
            restore(ALL/"runs")
        run("scripts/reproduce_stage.py", "analysis", str(ROOT))
    elif name == "check":
        run("scripts/reproduce_checks.py", str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["full", "replay", "tests", "smoke"])
    parser.add_argument("--name", help="new study name under runs/studies")
    parser.add_argument("--from", dest="start", choices=STAGES)
    parser.add_argument("--until", choices=STAGES, default="check")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if sys.version_info[:2] != (3,12) or not __debug__:
        parser.error("Use CPython 3.12 without -O")
    os.chdir(ROOT)
    workspace.prepare(ROOT)
    if args.mode in ("tests", "smoke"):
        if args.mode=="tests":
            run("-m", "pytest", "-q")
        else:
            os.environ.update(HEATWISE_CFD_SMOKE="1", HEATWISE_M1_SMOKE="1")
            run("-m", "pytest", "-q", "tests/test_m1.py::test_m1_smoke",
                "tests/test_cfd_pipeline.py::test_real_cfd")
        return
    live = args.mode=="full"
    if live:
        workspace.verify()
    else:
        from checkpoints import snapshot, frozen, sampling
        frozen.verify()
        sampling.verified()
        snapshot()
    if live:
        for tool in ("wmake","gmsh","blockMesh","checkMesh","splitMeshRegions","g++","make","time"):
            if not shutil.which(tool):
                parser.error(f"Missing executable {tool}")
    name = args.name or args.mode
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*",name):
        parser.error("Invalid study name")
    study = ROOT/"runs/studies"/name
    marker = study/"reproduction.json"
    if args.start and args.resume:
        parser.error("Choose either --from or --resume")
    if args.start or args.resume:
        if not marker.is_file():
            parser.error(f"No checkpoint in {study}")
    else:
        if study.exists():
            parser.error(f"{study} exists. Use --resume or choose another --name")
        workspace.new_study(ROOT,name,"raw")
        marker.write_text(json.dumps(dict(mode=args.mode,inputs=inputs(),completed=[]),indent=2))
    os.chdir(study)
    os.environ.update(PYTHONPATH=".:src", HEATWISE_STUDY_MODE=args.mode)
    with Path(".study.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        state=json.loads(marker.read_text())
        if state["mode"]!=args.mode or state["inputs"]!=inputs():
            parser.error("Study mode or original inputs changed. Start with a new --name")
        start=STAGES.index(args.start) if args.start else len(state["completed"])
        stop=STAGES.index(args.until)+1
        if state["completed"] != list(STAGES[:len(state["completed"])]):
            parser.error("Invalid checkpoint history")
        if start>len(state["completed"]) or (start>=stop and (start,stop)!=(len(STAGES),len(STAGES))):
            parser.error("Missing prerequisite checkpoint or reversed range")
        if start==len(STAGES) and stop==len(STAGES):
            start-=1
        state["completed"]=state["completed"][:start]
        def save():
            marker.with_suffix(".tmp").write_text(json.dumps(state,indent=2)+"\n")
            marker.with_suffix(".tmp").replace(marker)
        state["elapsed_s"]={k:v for k,v in state.get("elapsed_s",{}).items() if k in state["completed"]}
        verdict = Path("comparison.json")
        if verdict.exists():
            verdict.write_text(json.dumps(dict(mode=args.mode,status="INCOMPLETE"))+"\n")
        save()
        for key in STAGES[start:stop]:
            then=time.monotonic()
            print(f"\n[{args.mode}] {key} | {study}",flush=True)
            stage(key,live)
            state["completed"].append(key)
            state.setdefault("elapsed_s",{})[key]=round(time.monotonic()-then,2)
            save()
            print(f"PASS {key} ({time.monotonic()-then:.1f} s)")
        print("Completed:", *state["completed"])


if __name__=="__main__":
    main()
