> Historical Stage I analysis. The [measured S migration](setpoint.md) supersedes the input contract and fan mapping.

# Tunnel airflow from the experimental fan signal

For the three-input twin, retain F as the independent fan coordinate. Use this development estimate internally for tunnel volume flow in m³/h.

**Q(F) = 484.444594 F^(1/3) − 68.069695**, for **0.120 ≤ F ≤ 0.766**.

The [saved model](../results/airflow/model.json) contains full precision. The range is an operating guard, with sparse support in the gaps. A negative intercept rules out extension to fan-off conditions. The cube root was motivated by fan affinity scaling. Neither a physical power unit for F nor an ideal fan model follows from the fit. The offset is empirical. The exploratory reference supplied for comparison was never used to initialize or constrain the regression.

## Evidence and sample definition

The [air dictionary](../data/raw/DATA_DICTIONARY.csv) identifies tunnel_fan_power_raw as low confidence with unit unverified, tunnel_airflow_m3_h as venturi WT3-SA2 flow in m³/h and tunnel_fan_setpoint_fraction as a separate low-confidence fractional control setting. The last field is checked and retained for diagnostics only. case_id is present in the [raw air CSV](../data/raw/ocp_air_cooling_5min.csv). Its derivation is documented in the [curation notes](../data/raw/README.md) and [case schedule](../data/raw/CASES.csv), outside the channel dictionary.

Apply the [split](../configs/experiments/validation.json) before fitting. Exclude 25 unlabeled transitions and all 309 records from case 4. Use all 999 labeled development samples to estimate the signal-to-flow relation, including workload changes within cases. This avoids conditioning a tunnel sensor calibration on CPU temperature stability. All development pairs were finite and positive, timestamps unique and setpoints in [0,1]. Retain repeated signal values at distinct timestamps. No smoothing, imputation, trimming or temperature-based filtering was applied.

| Case | Pairs | Raw F band | Mean F | Mean Q (m³/h) |
|---|---:|---|---:|---:|
| 1 | 249 | 0.120–0.145 | 0.1284 | 176.78 |
| 2 | 304 | 0.213–0.266 | 0.2439 | 234.41 |
| 3 | 237 | 0.338–0.391 | 0.3647 | 277.63 |
| 5 | 209 | 0.677–0.766 | 0.7202 | 366.19 |

## Model choice

Fit individual pairs by unweighted least squares in measured Q. Use polynomial regression in F or its cube root and nonlinear least squares for the power law, initialized from a log-linear fit on training pairs. Omit each entire development case in turn. Score omitted predictions pooled across records and select by the equal-weight mean of the four case RMSEs among positive increasing candidates. The latter limits the influence of differing case durations. Errors are predicted minus measured Q in m³/h.

| Model | Pooled R² | MAE | RMSE | Mean case RMSE |
|---|---:|---:|---:|---:|
| Linear | 0.6995 | 29.27 | 36.37 | 32.22 |
| Quadratic | 0.8182 | 17.55 | 28.29 | 20.66 |
| Power law | 0.9924 | 4.80 | 5.77 | 5.59 |
| Offset cube root | 0.9969 | 2.97 | 3.69 | 3.47 |

The two-parameter cube root wins on both error summaries and avoids estimating an exponent. All four full fits have positive minimum flow and slope over the development envelope. The implementation checks derivative endpoints analytically and includes a convex quadratic's interior minimum when applicable. For the selected fit the lower bounds are 170.88 m³/h and 192.89 m³/h per unit raw F. Omitting case 5 makes the quadratic turn downward within the intended envelope and its case 5 RMSE reaches 60.10 m³/h.

[Curve comparison and case means](../results/airflow/curves.pdf) · [Omitted-case residuals](../results/airflow/residuals.pdf) · [Fit and pooled metrics](../results/airflow/metrics.csv) · [Fold coefficients and checks](../results/airflow/folds.csv) · [Paired predictions](../results/airflow/predictions.csv)

## Residuals and limits

| Omitted case | Test relative to training F | Bias | RMSE | Within-case R² | Error correlation with F |
|---|---|---:|---:|---:|---:|
| 1 | Below | −1.15 | 3.76 | 0.750 | −0.94 |
| 2 | Interior gap | +0.26 | 4.75 | 0.707 | −0.86 |
| 3 | Interior gap | +0.49 | 2.78 | 0.793 | −0.63 |
| 5 | Above | −0.11 | 2.58 | 0.390 | +0.38 |

Small case-average biases hide systematic local slopes. Case 5 has a narrow Q range, so small absolute errors still explain relatively little within-case variation. The pooled R² largely reflects differences between bands. The largest absolute omitted error is 10.18 m³/h. Serial measurements within four groups provide limited independent evidence. These are development scores used for selection. Case 4 remains unscored. Its inputs lie in the large gap between cases 3 and 5.

[Development windows](../data/derived/development_airflow.csv) retain measured Q in both original units and m³/s. predicted_tunnel_airflow_m3_h evaluates the full development fit at each window mean F. oof_predicted_tunnel_airflow_m3_h omits that window's entire case when estimating coefficients for the selected form. The [15-window check](../results/airflow/steady_oof.json) gives RMSE 3.27 m³/h. This compares Q(mean F) with mean measured Q. Future fold-specific CFD studies must refit the mapping on their own training cases and keep the held-out measurements separate. Tunnel Q still requires independent flow allocation and bypass assumptions before use as a server boundary.

## Reproduction

From the repository root with the [Linux environment](README.md) activated, run the following commands. Only the presentation step needs PyMuPDF.

```bash
python -m thermal_twin.airflow
python -m pytest -q
python -m pip install pymupdf==2.2
# Only when rebuilding from the original in a clean checkout
python presentation/extend_airflow.py
python presentation/extend_relationships.py
```

The extension reads the original shortened PDF, inserts slides 5a–5c after preprocessing and writes [the expanded deck](../presentation/pdf/heatwise-thermal-twin-shortened.pdf). Rebuild it after recompiling the source deck.

```python
from thermal_twin.airflow import airflow_m3_h

q = airflow_m3_h(0.35)  # m³/h
```

Pass model_path explicitly outside the repository root. Nonfinite values and extrapolation beyond the envelope raise ValueError. Gap predictions are allowed but carry the limitations above.
