"""Input-only nested design and restricted M1 pilot. No test execution."""
from itertools import combinations
from pathlib import Path
import sys
import time
import numpy as np
import pandas as pd
import scipy
from scipy.spatial.distance import pdist, cdist
from scipy.stats import qmc
from thermal_twin import cfd, cfd_batch as batch, validation_v1 as gate

SPEC = Path("configs/experiments/sampling_v1.json")
CFG = gate.load(SPEC)
STAGES = CFG["stages"]
REF = Path(CFG["reference"])
BOUNDS = np.array([gate.load(REF)["marginals"][col] for col in gate.sp.X])
OUT = Path("results/sampling_v1")
DATA = Path("data/synthetic")/CFG["dataset"]
LOCK = DATA/"freeze.json"
PAIR = list(combinations(range(3),2))


def patterns(prefix=()):
    if len(prefix)==6:
        yield prefix
        return
    for j in range(12):
        p = prefix+(j,)
        if all(len({x*n//12 for x in p})==len(p) for n in (2,3,4,6) if n>=len(p)):
            yield from patterns(p)


def nested(seed,swaps):
    rng = np.random.default_rng(seed)
    options = np.array(list(patterns()))
    slices = [(0,2),(2,3),(3,4),(4,6)]
    columns = []
    for _ in range(3):
        slots = options[rng.integers(len(options),size=25)]+12*np.arange(25)[:,None]
        col = np.concatenate([rng.permutation(slots[:,i:j].ravel()) for i,j in slices])
        columns.append((col+rng.random(150))/300)
    x = np.column_stack(columns)
    # Within-increment swaps leave every cumulative marginal intact.
    start = 0
    for n in STAGES.values():
        u = x[:n]
        def loss():
            return n*n*qmc.discrepancy(u)+.004/pdist(u).min()**2
        best = loss()
        for _ in range(swaps):
            a,b = rng.choice(np.arange(start,n),2,replace=False)
            k = rng.integers(3)
            u[a,k],u[b,k] = u[b,k],u[a,k]
            trial = loss()
            if trial<best:
                best = trial
            else:
                u[a,k],u[b,k] = u[b,k],u[a,k]
        start = n
    return x


def quality(x):
    n = len(x)
    bins = [len(np.unique((v*n).astype(int))) for v in x.T]
    faces = np.r_[(x<.1).sum(axis=0),(x>=.9).sum(axis=0)]
    metrics = dict(n=n,CD=qmc.discrepancy(x),min_distance=pdist(x).min(),
                   duplicates=n-len(np.unique(x,axis=0)),latin=min(bins)==n,
                   interior=int(((x>=.1)&(x<.9)).all(axis=1).sum()),
                   worst_face_gap=max(x.min(axis=0).max(),1-x.max(axis=0).min()))
    for i,k in enumerate("PTS"):
        metrics[k+"_bins"] = bins[i]
        metrics[k+"_low"],metrics[k+"_high"] = faces[i],faces[i+3]
    for i,j in PAIR:
        key = "PTS"[i]+"PTS"[j]
        metrics[key+"_CD"] = qmc.discrepancy(x[:,[i,j]])
        metrics[key+"_5x5"] = len(np.unique((5*x[:,[i,j]]).astype(int),axis=0))
    return metrics


def pilot_indices(x):
    # Nearest center, highest power minus cooling, then farthest-first.
    chosen = [int(np.linalg.norm(x-.5,axis=1).argmin()),int((x[:,0]-x[:,2]).argmax())]
    while len(chosen)<10:
        chosen.append(int(cdist(x,x[chosen]).min(axis=1).argmax()))
    return chosen


def frame(x,prefix):
    a = pd.DataFrame(qmc.scale(x,*BOUNDS.T),columns=batch.COLUMNS[1:])
    a.insert(0,"sample_id",[f"{prefix}{i:03d}" for i in range(1,len(a)+1)])
    return a


def generate():
    x = nested(CFG["train_seed"],CFG["swaps"])
    z = qmc.Sobol(3,scramble=True,seed=CFG["sobol_seed"]).random_base2(8)[:150]
    test = qmc.LatinHypercube(3,seed=CFG["test_seed"],optimization="random-cd").random(50)
    rows = [dict(method=k,stage=s,**quality(a[:n])) for k,a in [("nested",x),("Sobol",z)]
            for s,n in STAGES.items()]
    rows.append(dict(method="test_LHS",stage="test",**quality(test)))
    if not all(r["latin"] for r in rows if r["method"]!="Sobol") or pdist(np.vstack([x,test])).min()<=0:
        raise ValueError("Invalid design")
    train = frame(x,"tr")
    ids = train.iloc[pilot_indices(x[:50])].sample_id.tolist()
    return train,frame(test,"te"),pd.DataFrame(rows),ids,float(cdist(x,test).min())


def freeze():
    snap = gate.check()
    if LOCK.exists():
        raise FileExistsError(LOCK)
    train,test,metrics,ids,separation = generate()
    DATA.mkdir(parents=True,exist_ok=True)
    OUT.mkdir(parents=True,exist_ok=True)
    for name,d in [("train",train),("test",test)]:
        d.to_csv(DATA/(name+".csv"),index=False,mode="x")
    metrics.to_csv(OUT/"quality.csv",index=False)
    files = [SPEC,REF,gate.SPEC,Path(__file__),DATA/"train.csv",DATA/"test.csv"]
    cfd.save(LOCK,dict(hashes={str(p.relative_to(Path.cwd()) if p.is_absolute() else p):cfd.digest(p.read_bytes()) for p in files},
             numpy=np.__version__,scipy=scipy.__version__,pilot_ids=ids,min_cross_distance=separation,
             model=snap["version"],bounds=BOUNDS.tolist(),stages=STAGES))
    print(metrics.iloc[:,:8].to_string(index=False),ids)


def verified():
    lock = gate.load(LOCK)
    if any(cfd.digest(Path(k).read_bytes())!=v for k,v in lock["hashes"].items()):
        raise ValueError("Frozen study changed")
    return lock


def pilot():
    lock = verified()
    snap = gate.check()
    design = batch.read_design(DATA/"train.csv")
    ids = lock["pilot_ids"]
    if len(set(ids))!=10 or not set(ids)<=set(r["sample_id"] for r in design[:50]):
        raise ValueError("Invalid pilot")
    options = dict(variant="M1",mesh_level="coarse",physical=snap["candidate"]["physical"])
    if cfd.configuration(**options)!=snap["model"]["configuration"]:
        raise ValueError("Configuration mismatch")
    start = time.monotonic()
    runs = batch.batch(design,dataset=CFG["dataset"],partition="train",stage=50,options=options,
                       workers=CFG["workers"],ids=ids)
    timing = OUT/"timing.json"
    if not timing.exists():
        cfd.save(timing,dict(elapsed_s=time.monotonic()-start,workers=batch.parallelism(CFG["workers"],"coarse")))
    if any(r["status"]!="success" for r in runs.values()):
        raise RuntimeError("Review failed samples")


if __name__=="__main__":
    {"freeze":freeze,"pilot":pilot}[sys.argv[1]]()
