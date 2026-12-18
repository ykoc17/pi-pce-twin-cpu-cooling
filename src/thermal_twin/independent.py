"""Approved post-freeze test batch for M1-A-cubic-v1."""
import time
import uuid
from thermal_twin import surrogate_freeze as frozen
from thermal_twin.production import BASE, CFG, DATA, batch, cfd, gate, now, s


def checked():
    manifest = frozen.verify()
    s.verified()
    snap = gate.check()
    design = batch.read_design(DATA/"test.csv")
    opts = dict(variant="M1",mesh_level="coarse",physical=snap["candidate"]["physical"])
    if (frozen.sha(gate.SPEC) != manifest["sha256"]["cfd.json"]
            or cfd.configuration(**opts) != snap["model"]["configuration"]
            or len(design)!=50 or set(manifest["sample_ids"]) & {r["sample_id"] for r in design}):
        raise ValueError("Frozen experiment mismatch")
    return design, snap, opts


def execute():
    design, _, opts = checked()
    log = BASE/"execution"/("test-"+uuid.uuid4().hex+".json")
    workers = batch.parallelism(CFG["workers"],"coarse")
    info = dict(started=now(),workers=workers,freeze=frozen.MANIFEST,status="running")
    cfd.save(log,info)
    start = time.monotonic()
    try:
        records = batch.batch(design,dataset=CFG["dataset"],partition="test",stage=50,
                              options=opts,workers=workers)
        info["failures"] = {k:v.get("error") for k,v in records.items() if v["status"]!="success"}
        if info["failures"]:
            raise RuntimeError(info["failures"])
        info["status"] = "success"
    except BaseException as exc:
        info.update(status="failed",error=repr(exc))
        raise
    finally:
        info.update(finished=now(),elapsed_s=time.monotonic()-start)
        cfd.save(log,info)


if __name__ == "__main__":
    execute()


def publish():
    """Recheck native evidence and atomically archive the complete test partition."""
    import gzip
    import json
    from pathlib import Path
    import shutil
    import tempfile
    import pandas as pd
    from thermal_twin import production_release as release, setpoint

    design, snap, _ = checked()
    target = DATA/"releases"/frozen.VERSION
    if target.exists():
        raise FileExistsError(target)
    records = gate.load(BASE/"test/manifest.json")
    if set(records) != {r["sample_id"] for r in design}:
        raise ValueError("Incomplete test manifest")
    rows, evidence, failures = [], {}, []
    q = setpoint.airflow_m3_h(pd.Series(r["S_fraction"] for r in design))
    for i, (row, flow) in enumerate(zip(design, q, strict=True),1):
        sid = row["sample_id"]
        sample = dict(row, partition="test", sequence_index=i, Q_predicted_m3_h=float(flow))
        entry = records[sid]
        result, evidence[sid] = release.audit(sample,entry,snap,partition="test")
        rows.append(result)
        for path in (cfd.ROOT/"test"/entry["config_hash"]).glob("*/run.json"):
            attempt = gate.load(path)
            if attempt["status"]!="success":
                failures.append(dict(sample_id=sid,attempt=attempt))
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        dest = Path(temp)/"bundle"
        dest.mkdir()
        pd.DataFrame(rows).to_csv(dest/"test.csv",index=False)
        shutil.copyfile(DATA/"test.csv",dest/"inputs.csv")
        with gzip.open(dest/"records.json.gz","wt") as stream:
            json.dump(evidence,stream,allow_nan=False)
        cfd.save(dest/"failed_attempts.json",failures)
        cfd.save(dest/"manifest.json",records)
        jobs = [gate.load(p) for p in sorted((BASE/"execution").glob("test-*.json"))]
        if not jobs or any(j["status"]=="running" for j in jobs):
            raise ValueError("Missing or unfinished test batch")
        cfd.save(dest/"release.json",dict(freeze=frozen.MANIFEST,batches=jobs,
                 sha256={p.name:frozen.sha(p) for p in dest.iterdir()}))
        dest.rename(target)
