"""Development observations, diagnostic contrasts and case-wise prediction errors."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from thermal_twin.airflow import SETPOINT
from thermal_twin.experimental import POWER, FAN, AUX

CASES = {1: ("#00549f", "o"), 2: ("#c45000", "s"), 3: ("#00836d", "^"), 5: ("#833e89", "D")}
INK = "#203446"


def _points(ax, frame, x, y, dense=False):
    for case, (color, marker) in CASES.items():
        g = frame.loc[frame.case_id == case]
        ax.scatter(g[x], g[y], color=color, marker=marker, label=f"Case {case}",
                   s=12 if dense else 42, alpha=.32 if dense else .95,
                   edgecolors="none" if dense else "white", lw=.65, zorder=3)


def _save(fig, out, stem):
    for ext in ["pdf", "png"]:
        fig.savefig(out / f"{stem}.{ext}", dpi=320, bbox_inches="tight")
    plt.close(fig)


@plt.rc_context({"font.size": 10, "pdf.fonttype": 42, "axes.spines.top": False,
                 "axes.spines.right": False, "axes.edgecolor": "#738597",
                 "axes.grid": True, "grid.color": "#e1e7ec", "axes.axisbelow": True})
def figures(raw, steady, predictions, out):
    from thermal_twin.relationships import ALPHA, AIR_HEAT, GAP, fan_setpoint_fraction

    for target, name, ylabel, fits in [
        (SETPOINT, "setpoint", "Logged setpoint S (fraction)", ["cube_root"]),
        (ALPHA, "split", "CPU 1 share α", ["equal", "constant", "linear"]),
        (AUX, "electrical", "Nine-server power (W)", ["quadratic", "linear"])]:
        fig, ax = plt.subplots(figsize=(7.1, 4), layout="constrained")
        fan = target == SETPOINT
        frame, x = (raw, FAN) if fan else (steady, POWER)
        grid = np.linspace(frame[x].min(), frame[x].max(), 300)
        if target == ALPHA:
            shares = steady.filter(regex="^alpha_srv")
            ax.vlines(steady[x], shares.min(axis=1), shares.max(axis=1), lw=2,
                      color="#a3b6c1", label="Server range")
        if target == AUX:
            ax.scatter(steady[x], steady[AIR_HEAT]-steady[POWER], marker="x",
                       color="#647588", label="Air-side estimate minus P")
        _points(ax, frame, x, target, fan)
        for key, ls in zip(fits, ["-", "--", ":"]):
            sub = predictions[(predictions.target == target) & (predictions.model == key)]
            degree = {"equal": 0, "constant": 0, "linear": 1, "quadratic": 2}
            y = fan_setpoint_fraction(grid) if fan else np.polyval(
                np.polyfit(sub.x, sub.fitted, degree[key]), grid)
            ax.plot(grid, y, ls=ls, lw=1.6, color=INK, label=key.replace("_", " ").capitalize())
        ax.set(xlabel="Fan signal F (raw)" if fan else "Total CPU power P (W)", ylabel=ylabel)
        ax.legend(ncol=4, loc="lower center", bbox_to_anchor=(.5, 1), frameon=False, fontsize=9)
        _save(fig, out, name)

    fig, axes = plt.subplots(1, 2, figsize=(7.7, 4), layout="constrained", sharey=True)
    for ax, col, label in zip(axes, ["cpu2_mean_C", GAP],
                              ["Mean CPU 2 temperature (°C)", "CPU 1 − CPU 2 frequency (GHz)"]):
        _points(ax, steady, col, ALPHA)
        ax.axhline(.5, color=INK, lw=1, ls="--")
        ax.set_xlabel(label)
    axes[0].set_ylabel("CPU 1 share α")
    axes[1].legend(frameon=False, fontsize=9)
    _save(fig, out, "thermal_diagnostics")

    fig, axes = plt.subplots(3, 2, figsize=(9, 8), layout="constrained", sharey="row")
    for row, (target, pair, unit) in enumerate([
            (SETPOINT, ["power", "cube_root"], "S error (fraction)"),
            (ALPHA, ["constant", "linear"], "α error"),
            (AUX, ["linear", "quadratic"], "Electrical error (W)")]):
        for ax, key in zip(axes[row], pair):
            sub = predictions[(predictions.target == target) & (predictions.model == key)]
            _points(ax, sub, "x", "error", row == 0)
            ax.axhline(0, color=INK, lw=1)
            ax.set_title(key.replace("_", " ").capitalize(), loc="left", fontsize=10, weight="bold")
            ax.set_xlabel("F (raw)" if not row else "P (W)")
        axes[row, 0].set_ylabel(unit)
    axes[0, 0].legend(frameon=False, fontsize=8, loc="upper center", ncol=2)
    _save(fig, out, "omitted_case_errors")
