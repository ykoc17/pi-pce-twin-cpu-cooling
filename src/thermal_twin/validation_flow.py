"""Diagnostic-only adapter for the pipeline's native float input contract."""
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from thermal_twin import validation_v1 as g, cfd


def main():
    snap = g.check()
    d = g.design()
    mode = "measured_flow"
    q = pd.read_csv(g.sp.DATA/"held_out.csv",usecols=[g.ID,g.sp.FLOW]).set_index(g.ID)[g.sp.FLOW]
    folder = g.OUT/mode
    folder.mkdir(exist_ok=True,parents=True)
    def solve(sid):
        p,t,_ = d.loc[sid,g.sp.X]
        rec = cfd.run(P_W=float(p),T_inlet_C=float(t),Q_m3_h=float(q.at[sid]),variant="M1",
                      mesh_level="coarse",physical=snap["candidate"]["physical"],
                      root=g.ROOT/mode,partition="diagnostic")
        print(mode,sid,rec["status"],rec.get("error",""),flush=True)
        if rec["status"]!="success" or not all(rec["quality"].values()):
            cfd.save(folder/(sid+"_"+rec["run_id"]+"_failed.json"),rec)
            return False
        path = folder/(sid+".json")
        if path.exists() and g.load(path)!=rec:
            raise ValueError("Existing accepted record differs")
        cfd.save(path,rec)
        return True
    with ThreadPoolExecutor(2) as pool:
        ok = list(pool.map(solve,g.IDS))
    if not all(ok):
        raise RuntimeError("Review failed runs before scoring")


if __name__=="__main__":
    main()
