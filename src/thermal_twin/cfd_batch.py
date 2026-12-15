"""Append-only design registration and resumable, bounded local CFD execution."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import json
import os
from pathlib import Path
import re
import uuid

from thermal_twin import cfd, setpoint

CONFIG = Path("configs/cfd/pipeline.json")
COLUMNS = ("sample_id", "P_W", "T_inlet_C", "S_fraction")
STAGES = (50, 75, 100, 150)


def development(ids):
    frame = setpoint.load_development().set_index("observation_id")
    return [dict(zip(COLUMNS, [sid, *map(float, frame.loc[sid, setpoint.X])])) for sid in ids]


def read_design(path):
    with Path(path).open(newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != COLUMNS:
            raise ValueError(f"Expected CSV header {','.join(COLUMNS)}")
        rows = list(reader)
    for row in rows:
        for name in COLUMNS[1:]:
            row[name] = float(row[name])
    return rows


def parallelism(requested, level):
    if type(requested) is not int or requested not in (1, 2):
        raise ValueError("Select one or two local workers")
    available = int(re.search(r"MemAvailable:\s+(\d+)",Path("/proc/meminfo").read_text())[1])
    # Reserve 1 GiB for the host. Run fine grids serially.
    memory_slots = (available-1024**2)//({"coarse":1,"medium":2,"fine":3}[level]*1024**2)
    if memory_slots < 1:
        raise MemoryError("Insufficient available memory for this mesh")
    return min(requested, len(os.sched_getaffinity(0)), memory_slots, 1 if level=="fine" else 2)


def safe_id(value):
    if not isinstance(value,str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*",value):
        raise ValueError(f"Invalid identifier {value!r}")
    return value


def load(path):
    return json.loads(path.read_text()) if path.exists() else {}


def register(base, partition, design, stage, selected, signature):
    """Lock the entire supplied design, including rows queued for later stages."""
    with cfd.lock(base):
        path = base/"design.json"
        registry = load(path) or {"signature":signature,"points":{}}
        if registry["signature"] != signature:
            raise ValueError("Configuration changed. Choose a new dataset identifier.")
        points = registry["points"]
        owners = {tuple(v[c] for c in COLUMNS[1:]): k for k,v in points.items()}
        for i,row in enumerate(design,1):
            sid = safe_id(row["sample_id"])
            coords = tuple(row[c] for c in COLUMNS[1:])
            if owners.setdefault(coords,sid)!=sid:
                raise ValueError("Duplicate point or training/test leakage")
            record = dict(row,partition=partition,position=i)
            if points.setdefault(sid,record)!=record:
                raise ValueError("Cannot reassign a sample, its position or partition")
        cfd.save(path,registry)
        folder = base/partition
        folder.mkdir(exist_ok=True)
        request = dict(stage=stage,selected=list(selected),design_hash=cfd.digest(design))
        cfd.save(folder/f"request-{uuid.uuid4().hex}.json",request)


def publish(folder, sid, record):
    """Update the manifest first. Only successful samples enter the CSV."""
    with cfd.lock(folder):
        path = folder/"manifest.json"
        entries = load(path)
        old = entries.get(sid,{})
        if old.get("status")=="success":
            if old["config_hash"]!=record.get("config_hash"):
                raise ValueError("Refusing to replace a successful sample")
            record = old
        attempts = old.get("attempts",[])
        if record.get("run_id") and record["run_id"] not in attempts:
            attempts.append(record["run_id"])
        entries[sid] = dict(record,attempts=attempts)
        cfd.save(path,entries)
        rows = []
        for entry in sorted(entries.values(),key=lambda e:e["position"]):
            if entry["status"]=="success":
                rows.append({**entry["sample"],**{k:entry[k] for k in (
                    "partition","stage","variant","mesh_level","run_id","config_hash","Q_m3_h")},
                    **entry["outputs"]})
        if rows:
            tmp = folder/"samples.tmp"
            with tmp.open("w",newline="") as stream:
                writer = csv.DictWriter(stream,fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            tmp.replace(folder/"samples.csv")


def batch(design, *, dataset, partition, stage, options, workers=1, ids=None,
          root=cfd.ROOT):
    if partition not in ("train","test","development"):
        raise ValueError("Expected train, test or development")
    if not design or type(stage) is not int or not 1<=stage<=len(design):
        raise ValueError("Specify a cumulative prefix available in the design")
    if partition=="train" and stage not in STAGES:
        raise ValueError("Expected cumulative training stage 50, 75, 100 or 150")
    if partition=="test" and (stage!=50 or len(design)!=50):
        raise ValueError("Reserve an independent 50-point test design")
    cfg = cfd.configuration(**options)
    count = parallelism(workers,cfg["level"])
    variant = options.get("variant","M0")
    selected = {}
    seen = set()
    for i,row in enumerate(design,1):
        if set(row)!=set(COLUMNS) or row["sample_id"] in seen:
            raise ValueError("Expected unique IDs and canonical units")
        sid = safe_id(row["sample_id"])
        seen.add(sid)
        data = cfd.point(**{k:row[k] for k in COLUMNS[1:]})
        if i<=stage and (ids is None or sid in ids):
            selected[sid] = (i,row)
    if not selected or (ids is not None and set(ids)!=set(selected)):
        raise ValueError("Selection empty or outside requested stage")
    signature = cfd.identity(data,variant,cfg)
    signature.pop("inputs")
    base = Path(root)/"datasets"/safe_id(dataset)
    register(base,partition,design,stage,selected,signature)
    folder = base/partition

    def worker(sid):
        pos,row = selected[sid]
        entry = dict(position=pos,partition=partition,sample=row,variant=variant,
                     mesh_level=cfg["level"],stage=stage)
        try:
            run = cfd.run(**{k:row[k] for k in COLUMNS[1:]},partition=partition,root=root,**options)
            if {k:v for k,v in run["job"].items() if k!="inputs"} != signature:
                raise ValueError("Job environment changed during the batch")
            entry.update({k:v for k,v in run.items() if k!="job"})
            entry["Q_m3_h"] = run["job"]["inputs"]["Q_m3_h"]
        except Exception as exc:
            entry.update(status="failed",error=f"{type(exc).__name__}: {exc}")
        publish(folder,sid,entry)
        return entry

    records = {}
    with ThreadPoolExecutor(max_workers=count) as pool:
        futures = {pool.submit(worker,sid):sid for sid in selected}
        for future in as_completed(futures):
            sid = futures[future]
            records[sid] = future.result()
            print(sid,records[sid]["status"],records[sid].get("error",""),flush=True)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",type=Path,default=CONFIG)
    parser.add_argument("--dataset",default="M0-smoke")
    parser.add_argument("--partition",choices=("development","train","test"),default="development")
    parser.add_argument("--design",type=Path)
    parser.add_argument("--stage",type=int)
    parser.add_argument("--ids",nargs="+")
    parser.add_argument("--workers",type=int,choices=(1,2))
    args = parser.parse_args()
    cfg = load(args.config)
    ids = cfg.pop("development_ids",[])
    workers = cfg.pop("workers",1)
    if args.partition=="development":
        if args.design:
            parser.error("Use development_ids in the config for development runs")
        rows = development(ids)
    else:
        if not args.design or not args.stage:
            parser.error("Explicit design and stage required")
        rows = read_design(args.design)
    records = batch(rows,dataset=args.dataset,partition=args.partition,
                    stage=args.stage if args.stage is not None else len(rows),
                    options=cfg,workers=args.workers or workers,ids=args.ids)
    if any(r["status"]!="success" for r in records.values()):
        raise SystemExit(1)


if __name__=="__main__":
    main()
