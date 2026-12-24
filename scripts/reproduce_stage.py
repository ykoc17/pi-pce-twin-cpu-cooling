"""Publish and consume a study-local model without changing the original release."""
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile

import numpy as np
import pandas as pd

from thermal_twin import experimental_surrogates as es, surrogate_freeze as frozen
from thermal_twin import independent, independent_report, independent_plots

PINS = Path("study_digests.json")


def freeze(reference, live):
    with tempfile.TemporaryDirectory(dir=".") as temp:
        dest = Path(temp)/frozen.VERSION
        frozen.publish(dest, reproduce_against=reference/frozen.BUNDLE if live else None)
        # Compare actual predictions, not just model files or runtime metadata.
        for mode in ("primary", "measured_flow"):
            p = es.gate.OUT/(mode+".csv")
            a,b = pd.read_csv(p),pd.read_csv(reference/p)
            assert a.observation_id.equals(b.observation_id)
            keys = ["P_W","T_inlet_C","Q_m3_h","T_max_C","outlet_C","dp_Pa"]
            np.testing.assert_allclose(a[keys],b[keys],atol=1e-4,rtol=0)
        pins = dict(model=frozen.sha(dest/"manifest.json"),
                    case4=frozen.sha(es.gate.OUT/"manifest.json"))
        if frozen.BUNDLE.exists():
            frozen.verify(expected=pins["model"])
            assert pins==json.loads(PINS.read_text())
        else:
            frozen.BUNDLE.parent.mkdir(exist_ok=True)
            dest.rename(frozen.BUNDLE)
            PINS.write_text(json.dumps(pins,indent=2)+"\n")


def main(action, reference):
    live = os.environ["HEATWISE_STUDY_MODE"]=="full"
    if Path.cwd().parent != reference/"runs/studies":
        raise RuntimeError("Run via reproduce.sh inside its isolated copy")
    if action=="freeze":
        freeze(reference, live)
    pins=json.loads(PINS.read_text())
    if live:
        # Only this child process uses the digests pinned BEFORE test execution.
        # All downstream readers still verify the complete manifests and their files.
        frozen.MANIFEST = pins["model"]
        es.ARCHIVE = pins["case4"]
    frozen.verify()
    es.archived()
    if action=="evaluate":
        if live and not independent_report.ROOT.exists():
            independent.execute()
            independent.publish()
        independent_report.main()
        independent_plots.main()
        es.main()
    elif action=="analysis":
        sys.path.insert(0,str(Path("scripts").resolve()))
        for name in ("all_cases","fan_effectiveness","outlet_balance","calibration_changes",
                     "cubic_structure","input_coverage","coverage_3d","reference_sensitivity",
                     "throttling_grids"):
            print(f"  + {name}",flush=True)
            if name=="all_cases" and not live:
                from all_cases import analyze
                from checkpoints import snapshot
                analyze(snapshot())
            else:
                runpy.run_path(f"scripts/{name}.py",run_name="__main__")
    elif action!="freeze":
        raise ValueError(action)


if __name__=="__main__":
    main(sys.argv[1],Path(sys.argv[2]))
