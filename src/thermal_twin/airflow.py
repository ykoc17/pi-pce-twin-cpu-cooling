"""Empirical tunnel airflow in m³/h from the unscaled HEATWISE fan signal."""

import hashlib
import json
from pathlib import Path
import platform

import numpy as np
import pandas as pd
import scipy
from scipy.optimize import curve_fit

from configs.data_config import DEFAULT_DATA_PATH, SETPOINT
from thermal_twin.data import load_dataset, validate_dataset
from thermal_twin.experimental import FAN, FLOW, SPLIT, check_split, check_units, load_development

PREDICTED = "predicted_tunnel_airflow_m3_h"
OUTPUT = Path("results/airflow")
FORMULAS = {"linear": "a+b*F", "quadratic": "a+b*F+c*F**2",
            "power": "a*F**b", "cube_root": "a+b*cbrt(F)"}


def measurements(root=Path(".")):
    split = json.loads((root / SPLIT).read_text())
    check_split(split)
    dictionary = pd.read_csv(root / DEFAULT_DATA_PATH.parent / "DATA_DICTIONARY.csv")
    check_units(dictionary)
    air = dictionary[dictionary.file == DEFAULT_DATA_PATH.name]
    if air.set_index("column").at[SETPOINT, "unit"] != "fraction":
        raise ValueError("Unexpected fan setpoint unit")
    raw = load_dataset(root / DEFAULT_DATA_PATH)
    validate_dataset(raw)
    columns = ["case_id", "time_local", FAN, FLOW, SETPOINT]
    data = raw.loc[raw.case_id.isin(split["development"]), columns].copy()
    data["case_id"] = data.case_id.astype(int)
    for column in (FAN, FLOW, SETPOINT):
        data[column] = pd.to_numeric(data[column], errors="coerce")
    valid = np.isfinite(data[[FAN, FLOW]]).all(axis=1) & (data[FAN] > 0) & (data[FLOW] > 0)
    audit = dict(development_rows=len(data), invalid_pairs=int((~valid).sum()),
                 invalid_setpoints=int((~data[SETPOINT].between(0, 1)).sum()),
                 repeated_times=int(data.time_local.duplicated().sum()))
    if audit["repeated_times"] or set(data.loc[valid, "case_id"]) != set(split["development"]):
        raise ValueError("Duplicate times or missing development case")
    return data.loc[valid].reset_index(drop=True), audit


def evaluate(name, coeff, x):
    a, b = coeff["a"], coeff["b"]
    if name == "power":
        return a * x**b
    if name == "cube_root":
        return a + b * np.cbrt(x)
    if name == "quadratic":
        return a + b*x + coeff["c"]*x**2
    if name == "linear":
        return a + b*x
    raise ValueError(name)


def fit(name, data, response=FLOW, *, predictor=FAN):
    x, y = data[predictor].to_numpy(), data[response].to_numpy()
    if name == "power":
        # Log regression initializes the original-scale nonlinear least squares.
        b, intercept = np.polyfit(np.log(x), np.log(y), 1)
        params, _ = curve_fit(lambda f, a, b: a*f**b, x, y, p0=(np.exp(intercept), b))
    else:
        z = np.cbrt(x) if name == "cube_root" else x
        params = np.polynomial.polynomial.polyfit(z, y, 2 if name == "quadratic" else 1)
    return dict(zip("abc", map(float, params)))


def shape(name, coeff, domain):
    # Positive F. For every candidate the derivative is monotone or constant.
    x = np.array(domain)
    a, b = coeff["a"], coeff["b"]
    if name == "power":
        slope = a*b*x**(b-1)
    elif name == "cube_root":
        slope = b/(3*np.cbrt(x)**2)
    else:
        slope = b + 2*coeff.get("c", 0)*x
    minimum = evaluate(name, coeff, x).min()
    if name == "quadratic" and coeff["c"] > 0:
        vertex = np.clip(-b/(2*coeff["c"]), *domain)
        minimum = min(minimum, evaluate(name, coeff, vertex))
    return dict(min_Q_m3_h=float(minimum), min_slope=float(slope.min()),
                positive=bool(minimum > 0), increasing=bool(slope.min() > 0))


def metrics(y, predicted):
    error = predicted - y
    return dict(n=len(y), R2=1 - float(error @ error) / float(np.sum((y-y.mean())**2)),
                MAE=float(np.mean(abs(error))), RMSE=float(np.sqrt(np.mean(error**2))),
                bias=float(error.mean()), max_abs=float(abs(error).max()))


def compare(data, *, predictor=FAN):
    x, y = data[predictor].to_numpy(), data[FLOW].to_numpy()
    domain = [float(x.min()), float(x.max())]
    cases = sorted(data.case_id.unique().tolist())
    models, scores, folds = {}, [], []
    predictions = data.copy()
    for name, formula in FORMULAS.items():
        coeff = fit(name, data, predictor=predictor)
        fitted = evaluate(name, coeff, x)
        scores.append(dict(model=name, sample="fit", **metrics(y, fitted)))
        oof = np.empty_like(y, dtype=float)
        errors = []
        for case in cases:
            test = data.case_id.to_numpy() == case
            train = data.loc[~test]
            fold_coeff = fit(name, train, predictor=predictor)
            lo, hi = train[predictor].min(), train[predictor].max()
            oof[test] = evaluate(name, fold_coeff, x[test])
            score = metrics(y[test], oof[test])
            errors.append(score["RMSE"])
            score["error_F_correlation"] = np.corrcoef(oof[test] - y[test], x[test])[0, 1]
            folds.append(dict(model=name, omitted_case=case, train_min_F=lo, train_max_F=hi,
                              below=int(sum(x[test] < lo)), above=int(sum(x[test] > hi)),
                              **fold_coeff, **shape(name, fold_coeff, domain), **score))
        predictions[name + "_oof_m3_h"] = oof
        predictions[name + "_error_m3_h"] = oof - y
        scores.append(dict(model=name, sample="pooled_oof", **metrics(y, oof)))
        models[name] = dict(formula=formula, coefficients=coeff, **shape(name, coeff, domain),
                            mean_case_RMSE=float(np.mean(errors)))
    eligible = [k for k, v in models.items() if v["positive"] and v["increasing"]]
    selected = min(eligible, key=lambda k: models[k]["mean_case_RMSE"])
    model = dict(selected=selected, development_cases=cases, valid_F=domain,
                 observed_bands={str(k): [float(g[predictor].min()), float(g[predictor].max())]
                                 for k, g in data.groupby("case_id")}, models=models)
    folds = pd.DataFrame(folds)
    if predictor == SETPOINT:
        model["valid_S"] = model.pop("valid_F")
        for spec in models.values():
            spec["formula"] = spec["formula"].replace("F", "S")
        folds = folds.rename(columns=lambda c: c.replace("_F", "_S"))
    return model, pd.DataFrame(scores), folds, predictions


def airflow_m3_h(fan, model_path=OUTPUT / "model.json"):
    """Evaluate scalar or array F inside the development envelope, including gaps."""
    model = json.loads(Path(model_path).read_text())
    lo, hi = model["valid_F"]
    x = np.asarray(fan, dtype=float)
    if not np.all(np.isfinite(x) & (x >= lo) & (x <= hi)):
        raise ValueError(f"Expected finite raw F in [{lo}, {hi}]")
    key = model["selected"]
    return evaluate(key, model["models"][key]["coefficients"], x)


def main():
    from thermal_twin.airflow_plots import figures

    data, audit = measurements()
    model, scores, folds, predictions = compare(data)
    model.update(cleaning=audit, F=FAN, F_unit="unverified", Q=FLOW, Q_unit="m3/h",
                 selection="lowest equal-case mean RMSE among positive increasing full fits",
                 estimation="unweighted least squares in Q on labeled development pairs",
                 residual="prediction minus measurement in m3/h", setpoint=SETPOINT,
                 versions=dict(python=platform.python_version(), numpy=np.__version__,
                               pandas=pd.__version__, scipy=scipy.__version__),
                 sha256={p.as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in (DEFAULT_DATA_PATH, DEFAULT_DATA_PATH.parent / "DATA_DICTIONARY.csv",
                                   SPLIT, Path("data/derived/development.csv"))})
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "model.json").write_text(json.dumps(model, indent=2, allow_nan=False) + "\n")
    means = data.groupby("case_id").agg(n=(FAN, "size"), mean_F=(FAN, "mean"),
                                        mean_Q_m3_h=(FLOW, "mean"), mean_setpoint=(SETPOINT, "mean"))
    for name, frame in (("metrics", scores), ("folds", folds), ("predictions", predictions),
                        ("case_means", means.reset_index())):
        frame.to_csv(OUTPUT / f"{name}.csv", index=False, float_format="%.12g")
    steady = load_development()
    steady[PREDICTED] = airflow_m3_h(steady[FAN])
    key = model["selected"]
    steady["oof_" + PREDICTED] = np.nan
    for case, rows in steady.groupby("case_id"):
        coeff = fit(key, data.loc[data.case_id != case])
        steady.loc[rows.index, "oof_" + PREDICTED] = evaluate(key, coeff, rows[FAN].to_numpy())
    steady.to_csv("data/derived/development_airflow.csv", index=False, float_format="%.12g")
    check = metrics(steady[FLOW].to_numpy(), steady["oof_" + PREDICTED].to_numpy())
    (OUTPUT / "steady_oof.json").write_text(json.dumps(check, indent=2, allow_nan=False) + "\n")
    figures(model, predictions, means, OUTPUT)


if __name__ == "__main__":
    main()
