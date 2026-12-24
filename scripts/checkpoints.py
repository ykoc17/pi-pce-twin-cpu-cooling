"""Portable replay of archived CFD evidence, without importing a solver environment."""
from pathlib import Path
import numpy as np
import pandas as pd

from thermal_twin import cfd, experimental_surrogates as es, sampling_v1 as sampling
from thermal_twin import validation_v1 as gate, surrogate_freeze as frozen


def archived_path(name):
    """Two v1 manifest keys recorded the author's absolute module paths."""
    path = Path(name)
    if path.is_absolute():
        if path.parts[-3:] not in [("src","thermal_twin",file) for file in
                                  ("validation_report.py","validation_flow.py")]:
            raise ValueError(f"Unknown nonportable release path {name}")
        return Path(*path.parts[-3:])
    return path


def snapshot():
    if frozen.sha(gate.SPEC) != gate.SPEC.with_suffix(".sha256").read_text().strip():
        raise ValueError("Invalid CFD specification")
    snap=gate.load(gate.SPEC)["snapshot"]
    model=snap["model"]
    assert model["mapping_sha256"]==frozen.sha(cfd.MAPPING)
    assert snap["candidate"]==gate.load(gate.CAND)
    assert model["configuration"]==cfd.configuration("M1","coarse",snap["candidate"]["physical"])
    for filename, sha in model["code_sha256"].items():
        assert frozen.sha(Path("src/thermal_twin")/filename)==sha
    assert model["mesh_spec"]==gate.load(cfd.mesh.CONFIG)
    for filename, sha in model["cad_sha256"].items():
        assert frozen.sha(Path("geometry")/filename)==sha
    return snap


def case4():
    snap = snapshot()
    path = gate.OUT/"manifest.json"
    assert frozen.sha(path)==es.ARCHIVE
    for name,sha in gate.load(path)["hashes"].items():
        if frozen.sha(archived_path(name))!=sha:
            raise ValueError(f"Changed validation evidence {name}")
    held = pd.read_csv(gate.sp.DATA/"held_out.csv").set_index(gate.ID)
    groups=[]
    for mode in gate.MODES:
        d=pd.read_csv(gate.OUT/(mode+".csv"))
        assert d.observation_id.tolist()==gate.IDS
        for row in d.itertuples():
            sid=row.observation_id
            rec=gate.load(gate.OUT/mode/(sid+".json"))
            x=held.loc[sid]
            arg=dict(S_fraction=float(x[gate.sp.SETPOINT])) if mode=="primary" else dict(Q_m3_h=float(x[gate.sp.FLOW]))
            point=cfd.point(float(x[gate.sp.POWER]),float(x[gate.sp.INLET]),**arg)
            expected=dict(snap["model"],inputs=point)
            if mode!="primary":
                expected["mapping_sha256"]=None
            assert rec["job"]==expected and rec["status"]=="success" and all(rec["quality"].values())
            np.testing.assert_allclose(row.T_max_C,rec["outputs"]["T_max_C"])
        for target,col in gate.OBS.items():
            d[target+"_error_K"]=d[gate.PRED[target]]-d[col]
        groups.append(d)
    scores=gate.scores(pd.concat(groups))
    pd.testing.assert_frame_equal(scores,pd.read_csv(gate.OUT/"metrics.csv"),atol=1e-7,rtol=1e-7)
    scores.to_csv(gate.OUT/"recomputed.csv",index=False)


def design():
    train,test,quality,ids,_ = sampling.generate()
    for name,data in (("train",train),("test",test)):
        data.to_csv(sampling.DATA/(name+".csv"),index=False)
    assert ids==sampling.verified()["pilot_ids"]
    quality.to_csv(sampling.OUT/"quality.csv",index=False)


if __name__=="__main__":
    import sys
    {"case4":case4, "design":design}[sys.argv[1]]()
