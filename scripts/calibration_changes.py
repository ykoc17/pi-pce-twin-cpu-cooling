"""Regenerate the direct calibration comparison from case-balanced metrics."""
from pathlib import Path
import numpy as np
import pandas as pd
import json

src = Path("results/14_calibration")
out = Path("results/25_calibration_interpretation")
out.mkdir(exist_ok=True)
d = pd.read_csv(src/"direct.csv")
metrics = pd.read_csv(src/"metrics.csv").query("sample == 'direct'")
changes = metrics.pivot(index="output", columns="phase", values="case_balanced_rmse_K")
for phase in ("pre","post"):
    gap = d[phase+"2"] - d[phase+"1"] - (d.CPU2_C - d.CPU1_C)
    np.testing.assert_allclose(gap, d[phase+"_gap_error_K"])
    np.testing.assert_allclose((gap.pow(2).groupby(d.case_id).mean().mean())**.5,
                               changes.loc["gap",phase])
changes["unit"] = "K"
cfg = json.loads(Path("configs/cfd/calibration.json").read_text())
fit = json.loads((src/"optimizer.json").read_text())
changes.loc["H",["pre","post","unit"]] = [cfg["initial"],fit["rounded"],"W/(m³ K)"]
changes["change_percent"] = 100*(changes.post/changes.pre-1)
changes[["unit","pre","post","change_percent"]].to_csv(out/"changes.csv")
d[["window","case_id","pre_gap_error_K","post_gap_error_K"]].to_csv(out/"socket_gap.csv",index=False)
