"""Numerical release comparisons. Ignore timings, UUIDs and plot metadata."""
from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd

from thermal_twin import production_release, sampling_v1, validation_v1
from thermal_twin import surrogate_freeze as frozen, independent_report
from thermal_twin.standard_pce import StandardPCE

VERSION = frozen.VERSION


def check(reference):
    checks = []

    def compare(path, columns=None, atol=1e-4):
        got, expected = (pd.read_csv(p) for p in (path, reference/path))
        if columns:
            got,expected = got[columns], expected[columns]
        pd.testing.assert_frame_equal(got, expected, rtol=0, atol=atol, check_exact=False)
        checks.append(str(path))
        return got

    def value(label, actual, expected, tol):
        np.testing.assert_allclose(actual, expected, atol=tol, rtol=0, err_msg=label)
        print(f"PASS {label}: {actual:.7g} (reference {expected}, tolerance {tol})")
        checks.append(label)

    def read(path):
        return json.loads(Path(path).read_text())

    state = read("reproduction.json")
    pins = read("study_digests.json")
    frozen.verify(expected=pins["model"])
    assert pins["case4"]==frozen.sha(validation_v1.OUT/"manifest.json")
    if state["mode"]=="full":
        validation_v1.check()
    else:
        from checkpoints import snapshot
        snapshot()
    sampling_v1.verified()
    production_release.read_release("A")
    release = read(independent_report.ROOT/"release.json")
    assert release["freeze"]==pins["model"]
    for file,h in release["sha256"].items():
        assert frozen.sha(independent_report.ROOT/file)==h
    compare("data/processed/steady_state.csv", atol=1e-9)
    for stage in ("setpoint","workload"):
        for split in ("development","held_out"):
            compare(f"data/derived/{stage}/{split}.csv",atol=1e-8)
    for level, cells in zip(("coarse","medium","fine"), (24232,96928,387712)):
        mesh = read("results/mesh/summary.json")["levels"][level]
        assert mesh["total_cells"]==cells
        np.testing.assert_allclose(mesh["openings_m2"]["inlet"], .006604, rtol=1e-10)
    outputs = ["T_max_C","outlet_C","dp_Pa"]
    compare("results/cfd_pipeline/comparison.csv",["sample_id","T_max_C","outlet_C","delta_p_CFD_Pa"])
    for filename in ("mesh","sensitivity"):
        compare(f"results/verification/{filename}.csv",["run","accepted",*outputs])
    compare("results/verification/perturbations.csv")
    compare("results/M1/comparison.csv",["window","variant","mesh",*outputs])
    compare("results/power_split/comparison.csv",["observation_id","variant","mesh",*outputs])
    compare("results/physical/comparison.csv",["window","model",*outputs])
    opt=read("results/calibration/optimizer.json")
    value("Fitted H",opt["H"],6283.36527,.05)
    value("Selected H",opt["rounded"],6280,0)
    compare("results/calibration/metrics.csv")
    for mode in ("primary","measured_flow"):
        compare(f"results/validation_v1/{mode}.csv",["observation_id","peak_error_K",*outputs])
    for split,release_name in (("train","A"),("test",VERSION)):
        compare(sampling_v1.DATA/(split+".csv"),atol=1e-10)
        d=compare(sampling_v1.DATA/"releases"/release_name/(split+".csv"),
                  ["sample_id","status","numerically_valid","physically_admissible",*outputs])
        assert len(d)==50 and d.numerically_valid.all() and d.physically_admissible.all()
    candidates=compare("results/sequential_review/A/candidates.csv")
    assert read("results/sequential_review/A/recommendation.json")["recommendation"]=="STOP"
    for family in frozen.ROLES.values():
        path=frozen.BUNDLE/(family+".json")
        fit=StandardPCE.load(path)
        assert fit.degree==3
        np.testing.assert_allclose(fit.coefficients,StandardPCE.load(reference/path).coefficients,
                                   atol=1e-5,rtol=0)
        value(f"{family} CV RMSE",candidates.query("family==@family and degree==3").rmse_K.item(),.159819,.00005)
    a=Path("results/independent")/VERSION
    metrics=compare(a/"scores.csv")
    compare(a/"moments.csv",atol=.001)
    for r in metrics.query("region=='all_points'").itertuples():
        value(f"{r.family} test RMSE", r.rmse_K,.0784,.00005)
    b=Path("results/experimental_surrogates")/VERSION
    compare(b/"metrics.csv")
    all_cases=compare(b/"all-cases/metrics.csv")
    compare(b/"all-cases/windows.csv",["observation_id","classification","experimental_C",
                                     "CFD_C","standard_pce_C","pi_pce_C"])
    for row in all_cases.itertuples():
        print(f"{row.group}: n={row.windows}, M1 {row.M1_RMSE_K:.4f} K, cubic {row.cubic_RMSE_K:.4f} K")
    for path in ["23_fan_cooling_effectiveness/reductions","24_outlet_temp_discrepancy/case4",
                 "25_calibration_interpretation/changes","26_cubic_structure/terms",
                 "27_input_coverage/counts","28_reference_sensitivity/indices","29_throttling_grids/windows"]:
        compare("results/"+path+".csv",atol=.001)
    verdict = dict(mode=state["mode"],status="PASS",comparisons=checks,**pins)
    Path("comparison.json").write_text(json.dumps(verdict,indent=2)+"\n")
    print(f"PASS {state['mode']} | {len(checks)} comparisons | {Path.cwd()/'comparison.json'}")


if __name__=="__main__":
    check(Path(sys.argv[1]))
