"""Supplementary equal-window agreement using frozen M1 and both cubics."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import numpy as np

from thermal_twin import cfd, validation_v1 as gate, verification as v
from thermal_twin import experimental_surrogates as es, setpoint as sp

OUT = Path("results/22_experimental_validation/M1-A-cubic-v1/all-cases")


def prepare():
    snap = gate.check()
    (OUT/"runs").mkdir(parents=True, exist_ok=True)

    def simulate(sid):
        path = OUT/"runs"/f"{sid}.json"
        if path.exists():
            return
        x = v.operating(sid)
        x.pop("Q_m3_h")
        rec = cfd.run(**x, variant="M1", mesh_level="coarse",
                      physical=snap["candidate"]["physical"], partition="development")
        print(sid, rec["status"], rec.get("error", rec.get("outputs", {}).get("T_max_C")), flush=True)
        if rec["status"] != "success":
            cfd.save(path.with_name(rec["run_id"]+"_failed.json"), rec)
            raise RuntimeError(sid)
        cfd.save(path, rec)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(simulate, sorted(set(sp.load_development().observation_id)
                                       - set(snap["candidate"]["windows"]))))


def collect(snap=None):
    if snap is None:
        snap = gate.check()
    labels = pd.read_csv("data/derived/workload/development.csv",
                         usecols=["observation_id", "classification"])
    dev = sp.load_development().merge(labels, validate="one_to_one", on="observation_id")
    held = es.archived()
    rows = []
    for _, row in dev.iterrows():
        sid = row.observation_id
        fit = sid in snap["candidate"]["windows"]
        if fit != (row.classification == "no apparent"):
            raise ValueError(sid)
        if fit:
            rec = v.load(Path("results/calibration/runs")/f"{sid}_coarse_6280.json")["run"]
        else:
            rec = v.load(OUT/"runs"/f"{sid}.json")
        x = v.operating(sid)
        if (rec["job"] != dict(snap["model"], inputs=x) or rec["status"] != "success"
                or not all(rec["quality"].values())):
            raise ValueError(f"Frozen model or quality mismatch for {sid}")
        rows.append(dict(row, **x, inside_hull=True, run_id=rec["run_id"],
                         experimental_C=row[gate.OBS["peak"]], CFD_C=rec["outputs"]["T_max_C"]))
    d = pd.concat([pd.DataFrame(rows)[held.columns], held], ignore_index=True).sort_values("observation_id")
    if list(d.observation_id) != [f"ss_{i:04d}" for i in range(1, 20)]:
        raise ValueError("Missing or repeated window")
    d["partition"] = np.where(d.case_id == 4, "holdout", "development")
    d["used_for_calibration"] = d.observation_id.isin(snap["candidate"]["windows"])
    # Recover measured S before CSV rounding at the upper reference endpoint.
    raw = sp.aggregate(sp.load_dataset(), pd.read_csv(sp.DERIVED/"development.csv"))
    measured = d.observation_id.map(raw.set_index("observation_id")[sp.SETPOINT])
    d["CFD_S_fraction"] = d.S_fraction
    mask = d.partition.eq("development")
    np.testing.assert_allclose(measured[mask], d.loc[mask, "S_fraction"], atol=5e-13, rtol=0)
    d.loc[mask, "S_fraction"] = measured[mask]
    d, _ = es.evaluate(d)
    if not d.inside_reference.all():
        raise ValueError("Out-of-domain window")
    np.testing.assert_array_equal(d.standard_pce_C, d.pi_pce_C)
    return d


def analyze(snap=None):
    if snap is None:
        snap = gate.check()
    d = collect(snap)
    d.to_csv(OUT/"windows.csv", index=False)
    scores = []
    for group in ("normal", "all", "throttling"):
        sub = d[d.classification.isin(gate.GROUPS[group])]
        scores.append(dict(group=group, windows=len(sub), cases=sub.case_id.nunique(),
                           calibration_windows=sub.used_for_calibration.sum(),
                           **{name+"_RMSE_K": np.sqrt(np.mean(sub[col]**2)) for name, col in
                              [("M1", "CFD_error_K"), ("cubic", "standard_pce_total_K"),
                               ("cubic_vs_M1", "standard_pce_approx_K")]}))
    metrics = pd.DataFrame(scores)
    print(metrics.to_string(index=False))
    metrics.to_csv(OUT/"metrics.csv", index=False)
    cfd.save(OUT/"provenance.json", dict(surrogate_manifest=es.frozen.MANIFEST,
             validation_manifest=es.ARCHIVE, groups=gate.GROUPS, target=gate.OBS["peak"],
             weighting="equal per window", calibration=snap["candidate"],
             additional_runs=sorted(p.name for p in (OUT/"runs").glob("ss_*.json"))))
    plot(d)


def plot(d):
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 1, sharex=True, figsize=(10, 5.6), layout="constrained")
    x = np.arange(len(d))
    for ax in axes:
        for i in x[d.classification != "no apparent"]:
            ax.axvspan(i-.5, i+.5, color="#fff0d9", zorder=-2)
        for case, sub in d.groupby("case_id"):
            lo, hi = x[d.case_id == case][[0, -1]]
            ax.axvline(lo-.5, color=".75", lw=.8)
            if ax is axes[0]:
                ax.text((lo+hi)/2, 1.03, f"Case {case}" + (" (held out)" if case == 4 else ""),
                        transform=ax.get_xaxis_transform(), ha="center", fontsize=9)
        ax.grid(axis="y", alpha=.2)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].scatter(x, d.experimental_C, color="#23293e", label="Experiment")
    for offset, label, color, marker, col, err in [
            (-.13, "M1", "#007876", "s", "CFD_C", "CFD_error_K"),
            (.13, "Cubic PCE and PI-PCE", "#b4452e", "^", "standard_pce_C", "standard_pce_total_K")]:
        axes[0].scatter(x+offset, d[col], color=color, marker=marker, label=label)
        axes[1].bar(x+offset, d[err], width=.26, color=color)
    axes[0].set_ylabel("Maximum CPU temperature (°C)")
    axes[1].axhline(0, color=".2", lw=.8)
    axes[1].set(ylabel="Prediction − measured (K)", xlim=(-.5, len(d)-.5),
                xlabel="Steady window ID (ss_00xx)     •     Shading indicates suspected or strong throttling")
    axes[1].set_xticks(x, d.observation_id.str[-2:])
    fig.legend(loc="outside upper center", ncols=3, frameon=False)
    for ext in ("pdf", "png"):
        fig.savefig(OUT/f"agreement.{ext}", dpi=300)


if __name__ == "__main__":
    prepare()
    analyze()
