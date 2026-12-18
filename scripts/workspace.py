"""Linux checkout preparation and read-only release checks. No solver launches."""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import sys
import shutil

ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "scripts/results.tsv"


def destinations():
    for line in LAYOUT.read_text().splitlines():
        stage, *names = line.split()
        for name in names:
            yield name, stage if len(names) == 1 else stage + "/" + name


def link(path, target):
    """Create only missing links or Git's exact symlink text placeholders."""
    if path.is_symlink():
        if os.readlink(path) != target:
            raise ValueError(f"Unexpected link {path}")
        return
    if path.exists():
        if not path.is_file() or path.read_bytes() != target.encode():
            raise FileExistsError(path)
        path.unlink()
    path.symlink_to(target, target_is_directory=True)


def prepare(root):
    for name, target in destinations():
        dest = root / "results" / target
        dest.mkdir(exist_ok=True, parents=True)
        link(root / "results" / name, target)


def index_runs(root):
    """Build a lightweight browser without changing the address of any case."""
    view = root / "runs/by_model"
    view.mkdir(parents=True, exist_ok=True)
    records = []
    for partition in ("development", "diagnostic", "train", "test"):
        source = root / "runs/cfd/pipeline" / partition
        for path in sorted(source.glob("*/*/run.json")):
            entry = json.loads(path.read_text())
            job = entry["job"]
            variant, uid = job["variant"], entry["run_id"]
            if (not re.fullmatch(r"[a-zA-Z0-9_]+", variant) or uid != path.parent.name
                    or partition != entry["partition"] or entry["config_hash"] != path.parent.parent.name):
                raise ValueError(f"Inconsistent run identity in {path}")
            folder = view / variant / partition
            folder.mkdir(parents=True, exist_ok=True)
            data = job["inputs"]
            link(folder / uid, os.path.relpath(path.parent, folder))
            records.append([variant, partition, entry["status"], job["configuration"]["level"],
                            data["P_W"], data["T_inlet_C"], data.get("S_fraction"), data["Q_m3_h"],
                            entry.get("outputs", {}).get("T_max_C"), uid, path.parent.relative_to(root)])
    with (view / "index.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow("model partition status mesh P_W T_inlet_C S_fraction Q_m3_h T_max_C run_id directory".split())
        writer.writerows(sorted(records))
    print(f"Indexed {len(records)} pipeline attempts in {view}")


def new_study(root, name, start):
    """Make an isolated parameter workspace, without a test release or live links to it."""
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", name):
        raise ValueError("Use a single study name")
    dest = root / "runs/studies" / name
    dest.mkdir(parents=True, exist_ok=False)
    sources = ["src/thermal_twin", "configs", "geometry", "scripts"]
    if start == "raw":
        sources.append("data/raw")
    if start == "training":
        sources += ["data/synthetic/M1-v1-sequential/releases/A",
                    "results/10_verification/perturbations.csv",
                    "results/17_training_database/A/summary.json",
                    "results/05_setpoint/reference.json"]
    for source in sources:
        path = root / source
        if path.is_dir():
            skip = ["__pycache__", "*:Zone.Identifier"]
            if source == "configs" and start == "raw":
                skip.extend(["validation_v1.sha256", "validation_v1.json"])
            shutil.copytree(path, dest / source, ignore=shutil.ignore_patterns(*skip))
        else:
            (dest / source).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(path, dest / source)
    prepare(dest)
    print(f"Created {dest} starting at {start}. Run there with PYTHONPATH=.:src")


def verify():
    from thermal_twin import cfd, production_release, sampling_v1, surrogate_freeze, validation_v1
    for name, dest in destinations():
        if not (ROOT / "results" / name).samefile(ROOT / "results" / dest):
            raise ValueError(f"Run workspace.py prepare for {name}")
    surrogate_freeze.verify()
    sampling_v1.verified()
    release = production_release.read_release("A")
    cfg = json.loads(Path("configs/cfd/M1_calibrated.json").read_text())
    actual = cfd.configuration(**{k: cfg[k] for k in ("variant", "mesh_level", "physical", "solver")})
    snapshot = validation_v1.check()
    if actual != snapshot["model"]["configuration"]:
        raise ValueError("Calibrated development profile differs from frozen M1")
    print(f"Verified {snapshot['version']}, {len(release)} training rows and {surrogate_freeze.VERSION}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for action in ("prepare", "runs", "verify"):
        commands.add_parser(action)
    study = commands.add_parser("study", help="Create an isolated parameter workspace")
    study.add_argument("name")
    study.add_argument("--start", choices=("raw", "training"),default="raw")
    args = parser.parse_args()
    os.chdir(ROOT)
    sys.path[:0] = [str(ROOT), str(ROOT / "src")]
    if args.command == "study":
        new_study(ROOT, args.name, args.start)
    elif args.command == "prepare":
        prepare(ROOT)
    elif args.command == "runs":
        index_runs(ROOT)
    else:
        verify()
