"""Paired fan comparisons, using only existing M1 runs and frozen cubics."""
from pathlib import Path
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from thermal_twin import surrogate_freeze as frozen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/23_fan_cooling_effectiveness"
SOURCE = ROOT / "results/22_experimental_validation/M1-A-cubic-v1/all-cases/windows.csv"
GROUPS = {1030: [12, 16, 19], 1317: [11, 15]}
T0 = 45.0


def main():
    OUT.mkdir(exist_ok=True)
    model = frozen.load_frozen()
    comparison = frozen.load_frozen("comparison")
    windows = pd.read_csv(SOURCE, converters={"S_fraction": float})
    windows.index = windows.observation_id.str[-2:].astype(int)
    points, pairs, curves = [], [], []
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.4))
    for ax, (power, ids) in zip(axes, GROUPS.items()):
        g = windows.loc[ids].copy()
        if len(g) != len(ids) or not g.classification.eq("no apparent").all():
            raise ValueError("Check window IDs and throttling labels")
        s = g.S_fraction.to_numpy()
        if not np.all(np.diff(s) > 0):
            raise ValueError("Setpoints must increase")

        def fixed(settings):
            x = np.column_stack((np.full(len(settings), power),
                                 np.full(len(settings), T0), settings))
            y = model.predict(x)
            np.testing.assert_array_equal(y, comparison.predict(x))
            return y

        actual = model.predict(g[["P_W", "T_inlet_C", "S_fraction"]].to_numpy())
        for col in ("standard_pce_C", "pi_pce_C"):
            np.testing.assert_allclose(actual, g[col], atol=1e-10, rtol=0)
        g["reference_W"] = power
        g["fixed_cubic_C"] = fixed(s)
        g["adjustment_K"] = g.fixed_cubic_C - actual
        g["adjusted_experiment_C"] = g.experimental_C + g.adjustment_K
        points.append(g)
        for i, j in zip(ids, ids[1:]):
            pairs.append(pair(g, i, j))
        if len(ids) > 2:
            pairs.append(pair(g, ids[0], ids[-1]))
        grid = np.unique(np.r_[np.linspace(s.min(), s.max(), 251), s])
        y = fixed(grid)
        curves.append(pd.DataFrame(dict(P_W=power, T_inlet_C=T0, S_fraction=grid, cubic_C=y)))
        ax.plot(grid, y, color="#195796", lw=2.5, label="Cubic at fixed inputs")
        ax.scatter(s, g.experimental_C, color="#a93611", s=58, marker="o",
                   edgecolors="white", zorder=4, label="Measured at actual inputs")
        ax.scatter(g.CFD_S_fraction, g.CFD_C, facecolors="white", marker="D", s=105,
                   edgecolors="#007b69", linewidths=1.6, zorder=3, label="M1 at actual inputs")
        for a, t, k in zip(s, g.experimental_C, ids):
            ax.annotate(str(k), (a, t), xytext=(0, -17) if k == 11 else (0, 9 if k == 12 else -19),
                        textcoords="offset points", ha="center", color="#a93611", weight="bold")
        ax.set(title=f"{power:,} W   ·   45 °C", xlabel="Fan setpoint S (fraction)",
               xlim=(.666, .92), xticks=[.7, .75, .8, .85, .9])
        ax.set_ylim((75.6, 86.1) if power == 1030 else (85, 95.5))
        ax.spines[["right", "top"]].set_visible(False)
        ax.grid(alpha=.21)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Maximum CPU temperature (°C)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncols=3, frameon=False)
    fig.subplots_adjust(left=.085, right=.985, bottom=.245, top=.91, wspace=.2)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"cooling.{ext}", dpi=320)
    pd.concat(points).to_csv(OUT / "windows.csv", index=False)
    pd.concat(curves).to_csv(OUT / "curves.csv", index=False)
    df = pd.DataFrame(pairs)
    df.to_csv(OUT / "reductions.csv", index=False)
    print(df.round(4).to_string(index=False))
    (OUT / "metadata.json").write_text(json.dumps(dict(
        source=str(SOURCE.relative_to(ROOT)), source_sha256=frozen.sha(SOURCE),
        model_manifest_sha256=frozen.MANIFEST, groups=GROUPS, reference_inlet_C=T0,
        sign="lower S temperature minus higher S temperature"), indent=2)+"\n")


def pair(g, i, j):
    d = g.loc[i, g.select_dtypes(include="number").columns] - g.loc[j, g.select_dtypes(include="number").columns]
    step = -d.S_fraction
    deficit = d.experimental_C - d.standard_pce_C
    np.testing.assert_allclose(deficit, d.adjusted_experiment_C - d.fixed_cubic_C, atol=1e-10)
    return dict(reference_W=int(g.reference_W.iloc[0]), start=i, end=j, delta_S=step,
                measured_K=d.experimental_C, M1_K=d.CFD_C, cubic_K=d.standard_pce_C,
                adjusted_measured_K=d.adjusted_experiment_C, fixed_cubic_K=d.fixed_cubic_C,
                shortfall_K=deficit, adjusted_K_per_0p1=d.adjusted_experiment_C*.1/step,
                cubic_K_per_0p1=d.fixed_cubic_C*.1/step)


if __name__ == "__main__":
    main()
