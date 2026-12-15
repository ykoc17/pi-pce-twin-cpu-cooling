"""Canonical measured-setpoint release. Run from the checkout root."""

import hashlib
import json
from pathlib import Path
import platform

import numpy as np
import pandas as pd
import scipy
from scipy.spatial import Delaunay

from configs.data_config import DEFAULT_DATA_PATH, INPUT_COLUMNS, INPUT_UNITS, PRESSURE, SETPOINT
from thermal_twin import airflow, monotonic_pce as pce
from thermal_twin.experimental import (
    DERIVED, FAN, FLOW, INLET, POWER, SPLIT, TARGET_COLUMN, check_split, check_units, load_dataset,
)

OUT = Path("results/setpoint")
DATA = DERIVED / "setpoint"
X = list(INPUT_COLUMNS)
PRESSURES = [PRESSURE, "tunnel_pressure_WT3_SA7_Pa", "tunnel_pressure_WT3_SA8_Pa"]
SCHEDULE = DEFAULT_DATA_PATH.parent / "CASES.csv"
DICTIONARY = DEFAULT_DATA_PATH.parent / "DATA_DICTIONARY.csv"


def aggregate(raw, frozen):
    """Use inclusive case-specific windows without rerunning the selector."""
    times = pd.to_datetime(raw.time_local)
    rows = []
    for row in frozen.itertuples():
        mask = raw.case_id.eq(row.case_id) & times.between(row.start_time, row.end_time)
        expected = pd.date_range(row.start_time, row.end_time, freq="5min")
        window = raw.loc[mask, [SETPOINT, *PRESSURES]].apply(pd.to_numeric, errors="coerce")
        if len(window) != row.sample_count or not expected.equals(pd.DatetimeIndex(times[mask])):
            raise ValueError(f"{row.observation_id}: invalid time membership")
        if not window[SETPOINT].between(0, 1).all():
            raise ValueError(f"{row.observation_id}: invalid or missing S")
        if not np.isfinite(window.to_numpy()).all():
            raise ValueError(f"{row.observation_id}: incomplete pressure data")
        rows.append(window.mean())
    result = frozen.join(pd.DataFrame(rows, index=frozen.index))
    return result[[*frozen.columns[:7], *X, *result.columns.drop([*frozen.columns[:7], *X])]]


def prepare():
    split = json.loads(SPLIT.read_text())
    check_split(split)
    dictionary = pd.read_csv(DICTIONARY)
    check_units(dictionary)
    units = dictionary[dictionary.file == DEFAULT_DATA_PATH.name].set_index("column").unit
    if units[SETPOINT] != "fraction" or any(units[c] != "Pa" for c in PRESSURES):
        raise ValueError("Check source units")
    raw = load_dataset()
    schedule = pd.read_csv(SCHEDULE).set_index("case_id").dp_setpoint_kPa
    parts = {}
    for key, ids in split.items():
        frozen = pd.read_csv(DERIVED / f"{key}.csv")
        if set(frozen.case_id) != set(ids):
            raise ValueError("Unexpected case membership")
        parts[key] = aggregate(raw, frozen)
        parts[key]["dp_setpoint_kPa"] = frozen.case_id.map(schedule)
    all_rows = pd.concat(parts.values()).sort_values("observation_id")
    original = pd.read_csv("data/processed/steady_state.csv")
    pd.testing.assert_frame_equal(all_rows[original.columns].reset_index(drop=True), original)
    dev = raw.loc[raw.case_id.isin(split["development"])].copy()
    dev["case_id"] = dev.case_id.astype(int)
    if (not dev[SETPOINT].between(0, 1).all() or dev.time_local.duplicated().any()
            or not np.isfinite(dev[[*X, FAN, FLOW, PRESSURE]]).all().all()
            or (dev[[SETPOINT, FAN, FLOW]] <= 0).any().any()):
        raise ValueError("Review invalid paired development measurements")
    return parts, all_rows, dev


def load_development(root=Path(".")):
    """Read the S release without opening any reserved measurements."""
    split = json.loads((root / SPLIT).read_text())
    check_split(split)
    frame = pd.read_csv(root / DATA / "development.csv")
    if (set(frame.case_id) != set(split["development"]) or not frame.observation_id.is_unique
            or not frame[SETPOINT].between(0, 1).all() or not np.isfinite(frame[X]).all().all()):
        raise ValueError("Invalid canonical development release")
    return frame


def airflow_m3_h(setpoint, model_path=OUT / "model.json"):
    """Tunnel Q from measured S. Intervening gaps are allowed, extrapolation is rejected."""
    spec = json.loads(Path(model_path).read_text())
    if spec.get("predictor") != SETPOINT or spec["unit"] != "fraction":
        raise ValueError("Expected the measured fractional setpoint model")
    lo, hi = spec["valid_S"]
    x = np.asarray(setpoint, dtype=float)
    if not np.all(np.isfinite(x) & (x >= lo) & (x <= hi)):
        raise ValueError(f"S must lie in [{lo}, {hi}]")
    key = spec["selected"]
    return airflow.evaluate(key, spec["models"][key]["coefficients"], x)


def save(frame, name, index=False):
    frame.to_csv(OUT / f"{name}.csv", index=index, float_format="%.12g")


def dump(obj, name):
    (OUT / f"{name}.json").write_text(json.dumps(obj, indent=2, allow_nan=False)+"\n")


def mappings(dev):
    models, metrics, folds, residuals = {}, [], [], []
    paired = dev[["time_local", "case_id", *X, FAN, FLOW, PRESSURE]].copy()
    for symbol, col in [("S", SETPOINT), ("F", FAN)]:
        model, scores, cv, predictions = airflow.compare(paired, predictor=col)
        models[symbol] = model
        key = model["selected"]
        metrics.append(scores.assign(input=symbol))
        folds.append(cv.assign(input=symbol))
        paired[f"Q_{symbol}_oof"] = predictions[key+"_oof_m3_h"]
        paired[f"error_{symbol}"] = predictions[key+"_error_m3_h"]
        for case, g in [("pooled", paired), *paired.groupby("case_id")]:
            e = g[f"error_{symbol}"]
            residuals.append(dict(input=symbol, case=case, bias=e.mean(), sd=e.std(),
                                  r_P=e.corr(g[POWER]), r_T=e.corr(g[INLET]), r_input=e.corr(g[col])))
    spec = models["S"]
    spec.update(predictor=SETPOINT, unit="fraction", output=FLOW, n=len(dev),
                selection="minimum equal-case mean RMSE among positive increasing candidates",
                estimator="unweighted least squares in m3/h", comparison_F=models["F"],
                versions=dict(python=platform.python_version(), numpy=np.__version__,
                              pandas=pd.__version__, scipy=scipy.__version__),
                sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in
                        [DEFAULT_DATA_PATH, SPLIT, SCHEDULE, DICTIONARY, DERIVED/"development.csv"]})
    dump(spec, "model")
    save(pd.concat(metrics), "metrics")
    save(pd.concat(folds), "folds")
    save(pd.DataFrame(residuals), "residuals")
    save(paired, "paired")
    save(paired.groupby("case_id").mean(numeric_only=True), "case_means", True)
    return models, paired, pd.concat(folds)


def pressure(dev):
    records = []
    for col in (FLOW, SETPOINT, FAN):
        x, y = dev[col].to_numpy(), dev[PRESSURE].to_numpy()
        design = np.column_stack((x, x*x)) if col == FLOW else np.column_stack((np.ones(len(x)), x))
        oof = np.empty_like(y)
        for case in [None, *sorted(dev.case_id.unique())]:
            mask = dev.case_id.to_numpy() == case
            a, b = np.linalg.lstsq(design[~mask], y[~mask], rcond=None)[0]
            fit = design @ [a, b]
            oof[mask] = fit[mask]
            use = mask if case is not None else ~mask
            records.append(dict(input=col, sample="fit" if case is None else str(case),
                                a=a, b=b, **airflow.metrics(y[use], fit[use])))
        records.append(dict(input=col, sample="pooled_oof", **airflow.metrics(y, oof)))
    scores = pd.DataFrame(records)
    save(scores, "pressure")
    return scores


def thermal(dev):
    designs, predictions, scores, models = [], [], [], {}
    for omitted in [None, *sorted(dev.case_id.unique())]:
        train = dev if omitted is None else dev[dev.case_id != omitted]
        test = dev[dev.case_id == omitted]
        x = train[X].to_numpy()
        scaled = 2*(x-x.min(0))/np.ptp(x, axis=0)-1
        for degree in (1, 2):
            A = pce.basis(scaled, pce.indices(degree))
            designs.append(dict(omitted=omitted, degree=degree, n=len(A), terms=A.shape[1],
                                rank=np.linalg.matrix_rank(A), condition=np.linalg.cond(A)))
            for mono in (False, True):
                model = pce.fit_pce(x, train[TARGET_COLUMN], degree, monotonic=mono)
                key = f"{model.method}_{degree}"
                if omitted is None:
                    models[key] = {**model.to_dict(), "input_order": X}
                else:
                    predictions.append(test[["case_id", "observation_id", TARGET_COLUMN]].assign(
                        model=key, predicted_C=model.predict(test[X])))
    pred = pd.concat(predictions)
    for name, group in pred.groupby("model"):
        scores.append(dict(model=name, **pce.error_metrics(group.predicted_C, group[TARGET_COLUMN])))
    save(pd.DataFrame(designs), "design")
    save(pred, "pce_predictions")
    save(pd.DataFrame(scores), "pce_metrics")
    dump(models, "pce_models")


def main():
    from thermal_twin.setpoint_plots import figures

    parts, full, raw = prepare()
    OUT.mkdir(exist_ok=True, parents=True)
    DATA.mkdir(exist_ok=True, parents=True)
    dev, held = parts["development"], parts["held_out"]
    models, paired, folds = mappings(raw)
    for key, frame in parts.items():
        frame["Q_predicted_m3_h"] = airflow_m3_h(frame[SETPOINT])
        frame.to_csv(DATA / f"{key}.csv", index=False, float_format="%.12g")
    for key, frame in [("development", dev), ("full_descriptive", full)]:
        save(frame[X].describe(), key+"_statistics", True)
        for method in ("pearson", "spearman"):
            save(frame[X].corr(method), key+"_"+method, True)
    save(full.groupby("case_id")[X].agg(["min", "mean", "max"]), "case_domains", True)
    coverage = held[["observation_id", "case_id", *X]].copy()
    coverage["inside_box"] = (held[X].ge(dev[X].min()) & held[X].le(dev[X].max())).all(axis=1)
    coverage["inside_hull"] = Delaunay(dev[X]).find_simplex(held[X]) >= 0
    save(coverage, "coverage")
    dump(dict(input_order=X, reference="independent uniform design only",
              marginals={c: [dev[c].min(), dev[c].max()] for c in X}), "reference")
    dump(dict(inputs=X, units=INPUT_UNITS, missing_or_invalid_S=0, observations=len(full),
              bounds={k: v[X].agg(["min", "max"]).to_dict() for k,v in
                      [("development", dev), ("full_descriptive", full)]}), "domain")
    thermal(dev)
    figures(models, paired, folds, pressure(raw), full, dev)


if __name__ == "__main__":
    main()
