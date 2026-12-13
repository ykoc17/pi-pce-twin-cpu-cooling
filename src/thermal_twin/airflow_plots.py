"""Vector and print-resolution views of tunnel airflow and grouped errors."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from thermal_twin.airflow import FAN, FLOW, evaluate

STYLES = {
    "linear": ("Linear", "#8067a6", "--"),
    "quadratic": ("Quadratic", "#cc6500", "-."),
    "power": ("Power law", "#008678", ":"),
    "cube_root": ("Offset cube root", "#004e92", "-"),
}


def save(fig, output, stem):
    for suffix in ("pdf", "png"):
        fig.savefig(output / f"{stem}.{suffix}", dpi=320, bbox_inches="tight")
    plt.close(fig)


@plt.rc_context({"font.size": 10, "pdf.fonttype": 42, "axes.spines.top": False,
                 "axes.spines.right": False, "axes.edgecolor": "#738597",
                 "axes.grid": True, "grid.color": "#e1e7ec", "axes.axisbelow": True})
def figures(model, data, means, output):
    x = np.linspace(*model["valid_F"], 500)
    fig, ax = plt.subplots(figsize=(7.4, 4.3), layout="constrained")
    ax.scatter(data[FAN], data[FLOW], s=10, color="#50677d", alpha=.28, lw=0,
               label="5-minute pairs")
    for key, (label, color, ls) in STYLES.items():
        y = evaluate(key, model["models"][key]["coefficients"], x)
        ax.plot(x, y, color=color, ls=ls, lw=2, label=label)
    ax.scatter(means.mean_F, means.mean_Q_m3_h, marker="D", s=46, color="white",
               edgecolor="#172b42", lw=1.5, zorder=5, label="Case mean")
    for case, row in means.iterrows():
        ax.annotate(f"Case {case}", (row.mean_F, row.mean_Q_m3_h), (-23, 24),
                    textcoords="offset points", weight="bold", color="#172b42")
    ax.set(xlabel="Fan signal F (raw)", ylabel="Tunnel airflow Q (m³/h)", ylim=(150, 415))
    ax.legend(frameon=False, loc="lower right", ncol=2, fontsize=9)
    save(fig, output, "curves")

    fig, axes = plt.subplots(2, 2, figsize=(8, 5), sharex=True, layout="constrained")
    for ax, (key, (label, color, _)) in zip(axes.flat, STYLES.items()):
        errors = data[key + "_error_m3_h"]
        ax.axhline(0, color="#34495e", lw=.9)
        for case, group in data.groupby("case_id"):
            ax.scatter(group[FAN], errors.loc[group.index], s=9, alpha=.35, lw=0, color=color)
            ax.text(group[FAN].mean(), .92, f"C{case}", transform=ax.get_xaxis_transform(),
                    ha="center", va="top", fontsize=9)
        ax.margins(y=.35)
        ax.set_title(label, loc="left", fontsize=11, weight="bold", color=color)
    fig.supxlabel("Fan signal F (raw)", fontsize=10)
    fig.supylabel("Omitted-case prediction − measured Q (m³/h)", fontsize=10)
    save(fig, output, "residuals")
