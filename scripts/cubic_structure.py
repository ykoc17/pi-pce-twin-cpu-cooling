"""Read-only checks on the frozen cubic and its CFD response."""
from pathlib import Path
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from thermal_twin import pi_pce, standard_pce, surrogate_freeze as frozen

OUT = Path("results/26_cubic_structure")


def main():
    OUT.mkdir(exist_ok=True)
    model = frozen.load_frozen("comparison")
    np.testing.assert_array_equal(model.coefficients, frozen.load_frozen().coefficients)
    powers = standard_pce.indices(3)
    df = pd.DataFrame(powers, columns=["P", "T", "S"])
    df["degree"] = powers.sum(axis=1)
    df["coefficient"] = model.coefficients
    df["magnitude"] = df.coefficient.abs()
    df["term"] = ["".join(k+["", "", "²", "³"][n] for k,n in zip("PTS", a) if n)
                  or "constant" for a in powers]
    df.to_csv(OUT/"terms.csv", index=False)
    checks = {}
    for label, path in [("train", frozen.BUNDLE/"train.csv"),
                        ("test", Path("data/synthetic/M1-v1-sequential/releases")/frozen.VERSION/"test.csv")]:
        d = pd.read_csv(path)
        assert len(d) == 50 and d.numerically_valid.all()
        np.testing.assert_allclose(d.T_max_C, d[["CPU1_max_C", "CPU2_max_C"]].max(axis=1))
        gap = d.CPU2_max_C-d.CPU1_max_C
        checks[label] = dict(cpu2_hotter=int((gap>0).sum()), min_gap_K=float(gap.min()))
    for side in [5, 31]:
        grad = model.gradient(pi_pce.grid(model.bounds, side))
        checks[str(side)] = dict(minimum=grad.min(axis=0).tolist(), maximum=grad.max(axis=0).tolist())
    widths = np.ptp(model.bounds, axis=1)
    checks["unit_inlet_shift_coefficient_K"] = widths[1]/np.sqrt(12)
    checks["expected_interaction_ratio"] = widths[0]/np.sqrt(12)/model.bounds[0].mean()
    c = df.set_index("term").coefficient
    checks["PS_over_S"] = c.PS/c.S
    checks["PS2_over_S2"] = c["PS²"]/c["S²"]
    (OUT/"checks.json").write_text(json.dumps(checks,indent=2)+"\n")
    fig, ax = plt.subplots(figsize=(10.5,4.35),layout="constrained")
    data = df[df.degree>0].sort_values(["degree","magnitude"],ascending=[True,False])
    x = np.arange(len(data))
    ax.set_yscale("log")
    ax.bar(x,data.magnitude-1e-4,bottom=1e-4,width=.7,
           color=data.degree.map({1:"#244c73",2:"#00796e",3:"#af5121"}))
    for edge in (2.5,8.5):
        ax.axvline(edge,color=".75",lw=.8)
    for center, title in zip([1,5.5,13.5],["Degree 1","Degree 2","Degree 3"]):
        ax.text(center,40,title,ha="center",fontsize=13)
    ax.set(xlim=(-.6,18.6),ylim=(1e-4,120),ylabel="Absolute coefficient (K)")
    ax.set_xticks(x,data.term,fontsize=11)
    ax.set_axisbelow(True)
    ax.grid(axis="y",which="major",alpha=.22)
    ax.spines[["top","right"]].set_visible(False)
    for ext in ["pdf","png"]:
        fig.savefig(OUT/f"coefficients.{ext}",dpi=300)


if __name__ == "__main__":
    main()
