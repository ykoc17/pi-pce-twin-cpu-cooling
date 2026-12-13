"""Development-only actuator, socket share and electrical residual study."""

import hashlib
import json
from pathlib import Path
import platform

import numpy as np
import pandas as pd
import scipy

from configs.data_config import DEFAULT_DATA_PATH, WORKLOAD_COLUMN
from thermal_twin import airflow
from thermal_twin.airflow import SETPOINT
from thermal_twin.experimental import (
    AUX, CPU_COLUMNS, CPU_POWERS, FAN, FLOW, INLET, POWER, SERVER, SPLIT,
    load_dataset, load_development,
)

OUT = Path("results/relationships")
AIR_HEAT = "calc_air_heat_server_side_W"
GAP = "cpu1_minus_cpu2_GHz"
ALPHA = "alpha"
P2 = "P_squared_W2"
SHARES = [f"alpha_srv{i}" for i in range(1, 10)]
SPECS = {
    SETPOINT: dict.fromkeys(airflow.FORMULAS),
    ALPHA: {"equal": [], "constant": [], "linear": [POWER], "quadratic": [POWER, P2],
            "P_inlet": [POWER, INLET], "P_flow": [POWER, FLOW],
            "P_frequency_gap": [POWER, GAP], "P_cpu2_temp": [POWER, "cpu2_mean_C"]},
    AUX: {"constant": [], "proportional": [POWER], "linear": [POWER],
          "quadratic": [POWER, P2]},
}


def socket_shares(data):
    """Individual ratios plus the ratio of sums for a representative server."""
    power = data[list(CPU_POWERS)].to_numpy(float).reshape(-1, 9, 2)
    totals = power.sum(axis=2)
    shares = pd.DataFrame(power[:, :, 0] / totals, columns=SHARES, index=data.index)
    complete = np.isfinite(totals).all(axis=1)
    if not np.allclose(totals[complete].sum(axis=1), data.loc[complete, POWER], rtol=0, atol=1e-6):
        raise ValueError("Individual CPU powers disagree with reported P")
    shares[ALPHA] = power[:, :, 0].sum(axis=1) / data[POWER]
    shares.loc[~complete, ALPHA] = np.nan
    return shares


def tables():
    fan, audit = airflow.measurements()
    if audit["invalid_setpoints"] or audit["invalid_pairs"]:
        raise ValueError("Review invalid measurements before reusing the study")
    raw = load_dataset()
    raw = raw.loc[raw.case_id.isin(fan.case_id.unique())].copy()
    raw["case_id"] = raw.case_id.astype(int)
    raw = raw.join(socket_shares(raw))
    raw[AUX] = raw[SERVER] - raw[POWER]
    steady = load_development()
    steady = steady.join(socket_shares(steady))
    for cpu in (1, 2):
        freq = [f"cpu_freq_Hz__srv{i}_cpu{cpu}_mean" for i in range(1, 10)]
        raw[f"cpu{cpu}_mean_GHz"] = raw[freq].mean(axis=1, skipna=False) / 1e9
        raw[f"cpu{cpu}_mean_C"] = raw[list(CPU_COLUMNS[cpu-1::2])].mean(axis=1, skipna=False)
        steady[f"cpu{cpu}_representative_W"] = steady[list(CPU_POWERS[cpu-1::2])].mean(axis=1)
    raw[GAP] = raw.cpu1_mean_GHz - raw.cpu2_mean_GHz
    raw["observation_id"] = ""
    extras = [SETPOINT, AIR_HEAT, WORKLOAD_COLUMN, GAP, "cpu1_mean_GHz", "cpu2_mean_GHz",
              "cpu1_mean_C", "cpu2_mean_C"]
    for i, row in steady.iterrows():
        mask = raw.case_id.eq(row.case_id) & raw.time_local.between(row.start_time, row.end_time)
        window = raw.loc[mask, extras]
        if len(window) != row.sample_count or not np.isfinite(window.to_numpy()).all():
            raise ValueError(f"Incomplete window {row.observation_id}")
        raw.loc[mask, "observation_id"] = row.observation_id
        steady.loc[i, extras] = window.mean().to_numpy()
    steady = steady.copy()
    steady[P2] = steady[POWER]**2
    steady["air_heat_minus_cpu_W"] = steady[AIR_HEAT] - steady[POWER]
    steady["meter_minus_air_heat_W"] = steady[SERVER] - steady[AIR_HEAT]
    columns = ["case_id", "time_local", "observation_id", FAN, SETPOINT, FLOW, INLET,
               POWER, SERVER, AUX, ALPHA, *SHARES, *extras[1:]]
    return raw[columns].reset_index(drop=True), steady


def _fit_predict(train, test, target, name):
    if target == SETPOINT:
        coeff = airflow.fit(name, train, response=target)
        return coeff, airflow.evaluate(name, coeff, test[FAN].to_numpy())
    if name == "equal":
        return {"intercept": .5}, np.full(len(test), .5)
    features = SPECS[target][name]
    def design(frame):
        x = frame[features].to_numpy(float)
        return x if name == "proportional" else np.column_stack((np.ones(len(frame)), x))
    params, _, rank, _ = np.linalg.lstsq(design(train), train[target], rcond=None)
    if rank != len(params):
        raise ValueError("Rank deficient study design")
    labels = features if name == "proportional" else ["intercept", *features]
    return dict(zip(labels, params.tolist())), design(test) @ params


def compare(frame, target):
    """Fit on all development rows and refit separately in each omitted-case fold."""
    records, models, predictions = [], {}, []
    x = FAN if target == SETPOINT else POWER
    y = frame[target].to_numpy()
    for name in SPECS[target]:
        params, fitted = _fit_predict(frame, frame, target, name)
        base = dict(target=target, model=name)
        records.append(dict(**base, sample="fit", **airflow.metrics(y, fitted)))
        oof = np.empty(len(y))
        errors = []
        for case in sorted(frame.case_id.unique()):
            mask = frame.case_id.to_numpy() == case
            train, test = frame.loc[~mask], frame.loc[mask]
            coeff, oof[mask] = _fit_predict(train, test, target, name)
            scores = airflow.metrics(y[mask], oof[mask])
            errors.append(scores["RMSE"])
            records.append(dict(**base, sample="fold", omitted_case=int(case),
                                train_min=train[x].min(), train_max=train[x].max(),
                                coefficients=json.dumps(coeff), **scores))
        summary = dict(**base, sample="pooled_oof", mean_case_RMSE=np.mean(errors),
                       **airflow.metrics(y, oof))
        if target == ALPHA:
            watts = (oof-y)*frame[POWER].to_numpy()/9
            summary["socket_RMSE_W"] = np.sqrt(np.mean(watts**2))
        records.append(summary)
        models[name] = dict(coefficients=params, mean_case_RMSE=summary["mean_case_RMSE"])
        predictions.append(pd.DataFrame(dict(**base, case_id=frame.case_id,
            id=frame["time_local" if target == SETPOINT else "observation_id"],
            x=frame[x], measured=y, fitted=fitted, oof=oof, error=oof-y)))
    return models, pd.DataFrame(records), pd.concat(predictions, ignore_index=True)


def fan_setpoint_fraction(fan, model_path=OUT / "models.json"):
    """Estimate the logged setpoint fraction, without issuing an actuator command."""
    spec = json.loads(Path(model_path).read_text())["fan_mapping"]
    x = np.asarray(fan, dtype=float)
    lo, hi = spec["valid_F"]
    if not np.all(np.isfinite(x) & (x >= lo) & (x <= hi)):
        raise ValueError(f"Expected finite raw F in [{lo}, {hi}]")
    return airflow.evaluate(spec["name"], spec["coefficients"], x)


def auxiliary_electrical_candidate_W(power, *, candidate, model_path=OUT / "models.json"):
    """Compare electrical scenarios only. No default, heat fraction or spatial allocation."""
    if candidate not in ("linear", "quadratic"):
        raise ValueError("Choose linear or quadratic for the electrical study")
    spec = json.loads(Path(model_path).read_text())
    lo, hi = spec["steady_power_range_W"]
    x = np.asarray(power, dtype=float)
    if not np.all(np.isfinite(x) & (x >= lo) & (x <= hi)):
        raise ValueError(f"Expected total CPU power in [{lo}, {hi}] W")
    coeff = spec["candidates"][AUX][candidate]["coefficients"]
    return coeff["intercept"] + coeff[POWER]*x + coeff.get(P2, 0)*x**2


def main():
    from thermal_twin.relationship_plots import figures

    raw, steady = tables()
    OUT.mkdir(parents=True, exist_ok=True)
    models, metrics, predictions = {}, [], []
    for target in SPECS:
        models[target], scores, pred = compare(raw if target == SETPOINT else steady, target)
        metrics.append(scores)
        predictions.append(pred)
    scores = pd.concat(metrics, ignore_index=True)
    pred = pd.concat(predictions, ignore_index=True)
    fans = models[SETPOINT]
    winner = min(fans, key=lambda k: fans[k]["mean_case_RMSE"])
    domain = [raw[FAN].min(), raw[FAN].max()]
    if winner != "cube_root":
        raise ValueError("Reassess actuator relationship before publication")
    coeff = fans[winner]["coefficients"]
    ends = airflow.evaluate(winner, coeff, np.array(domain))
    if not 0 <= ends[0] < ends[1] <= 1:
        raise ValueError("Expected bounded increasing setpoint")
    metadata = dict(development_cases=sorted(raw.case_id.unique().tolist()),
        sample_counts=dict(fan=len(raw), complete_alpha=int(raw.alpha.count()), windows=len(steady)),
        fan_mapping=dict(name=winner, formula=airflow.FORMULAS[winner], coefficients=coeff,
                         valid_F=domain, predicted_fraction_range=ends.tolist(),
                         observed_F_bands=raw.groupby("case_id")[FAN].agg(["min","max"]).to_dict("index")),
        candidates=models, fan_formulas=airflow.FORMULAS,
        status="Fan association only for offline use. CPU split and electrical models are study candidates.",
        steady_power_range_W=[steady[POWER].min(), steady[POWER].max()],
        power_formula="intercept (zero if omitted) + sum(feature * coefficient); P_squared_W2 = P**2",
        alpha_definition="sum of nine CPU1 powers / total CPU power, complete records only",
        diagnostic_only=[GAP, "cpu2_mean_C", FLOW],
        units={FAN:"unverified", SETPOINT:"fraction", ALPHA:"fraction", AUX:"W for nine servers"},
        fit="Unweighted least squares on 5-minute fan records or steady window means for power",
        validation="Leave one development case out; equal-case mean RMSE; error = prediction - measured",
        versions=dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__,
                      scipy=scipy.__version__),
        sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in
                [DEFAULT_DATA_PATH, DEFAULT_DATA_PATH.parent/"DATA_DICTIONARY.csv", SPLIT,
                 Path("data/derived/development.csv")]})
    (OUT/"models.json").write_text(json.dumps(metadata, indent=2, allow_nan=False)+"\n")
    for frame in (raw, steady):
        frame["estimated_setpoint_fraction"] = fan_setpoint_fraction(frame[FAN])
    steady[[ALPHA, POWER, INLET, FLOW, GAP, "cpu2_mean_C", WORKLOAD_COLUMN, AUX]].corr().to_csv(
        OUT / "correlations.csv", float_format="%.12g")
    sensitivity = []
    for label, group in [("all", steady), ("cpu2_mean_below_94_C", steady[steady.cpu2_mean_C < 94])]:
        sensitivity.append(dict(subset=label, n=len(group), mean_alpha=group.alpha.mean(),
                                **{f"r_alpha_{x}": group.alpha.corr(group[x])
                                   for x in (POWER, INLET, FLOW, GAP)}))
    pd.DataFrame(sensitivity).to_csv(OUT / "thermal_sensitivity.csv", index=False)
    stats = []
    for sample, table in [("raw", raw), ("steady", steady)]:
        for case, group in [("all", table), *table.groupby("case_id")]:
            stats.append(group.describe().T.rename_axis("variable").reset_index().assign(
                sample=sample, group=case))
    for path, frame in [(OUT/"metrics.csv", scores), (OUT/"predictions.csv", pred),
                        (OUT/"statistics.csv", pd.concat(stats)),
                        (Path("data/derived/development_relationships.csv"), steady),
                        (OUT/"raw_diagnostics.csv", raw)]:
        frame.to_csv(path, index=False, float_format="%.12g")
    figures(raw, steady, pred, OUT)


if __name__ == "__main__":
    main()
