# Measured setpoint migration and roadmap

15 December 2026 · pre-CFD release for review

## Contract and reproducibility

**T_max = f(P, T_inlet, S)**. The [schema](../configs/twin.json) and configs.data_config.INPUT_COLUMNS establish the active order. Use the existing Linux environment from the repository root.

```bash
thermal-twin setpoint
python -m pytest -q
```

```python
from thermal_twin.setpoint import load_development, airflow_m3_h
from configs.data_config import INPUT_COLUMNS

windows = load_development()
inputs = windows[list(INPUT_COLUMNS)]
q = airflow_m3_h(inputs.iloc[:, 2])
```

The [release builder](../src/thermal_twin/setpoint.py) reads frozen case and window keys. It checks inclusive five-minute timestamps and all original fields, without calling the selector. The new [development table](../data/derived/setpoint/development.csv) and [reserved table](../data/derived/setpoint/held_out.csv) preserve 15 and 4 observations respectively. **Zero missing or invalid S values** across all 421 selected samples and 19 windows. All case IDs, observation IDs, operating periods and timestamps are unchanged. Only the measured fraction is averaged. Q_predicted_m3_h evaluates the development fit at mean S, separately from measured Q. Case 4 predictions have not been scored. Use the loader rather than concatenating releases.

The [dictionary](../data/raw/DATA_DICTIONARY.csv) defines total_cpu_power_W as reported power across 18 CPUs, distinct from total_server_power_W for the nine servers. server_inlet_air_temp_tunnel_C is the upstream tunnel reading. tunnel_fan_setpoint_fraction is the external fan control fraction (0–1, low-confidence label). tunnel_fan_power_raw remains an unverified-unit channel. tunnel_airflow_m3_h is venturi volume flow. Individual CPU watts, temperatures, the meter residual and all original diagnostics remain. T_max is the largest of the 18 interval means. SA3 measures differential across the server section in Pa. SA7 and SA8 are retained separately with uncertain roles.

| Window means | Development range | All 19, descriptive only |
|---|---:|---:|
| P (W) | 384.7353–1786.2258 | 384.7353–1786.2258 |
| T_inlet (°C) | 25–45.05556 | 25–45.05556 |
| S (fraction) | 0.435091–0.902143 | 0.435091–0.902143 |

The extrema coincide because case 4 falls within each marginal. Its S values span 0.784458–0.818386 in a sampling gap. Only ss_0015 and ss_0016 lie inside the development convex hull. Inlet and S have development Pearson r = 0.886. Independent coordinates describe the design freedom of the simulated twin. The [uniform reference](../results/setpoint/reference.json) is a design assumption. Controlled observations cannot establish operational probabilities.

[Input distributions and scatter](../results/setpoint/inputs.pdf) · [bounds](../results/setpoint/domain.json) · [case comparisons](../results/setpoint/case_domains.csv) · [coverage](../results/setpoint/coverage.csv) · [statistics and Pearson/Spearman matrices](../results/setpoint/)

## Paired airflow study

The same 999 five-minute records from cases 1, 2, 3 and 5 enter both regressions. All pairs passed finite and positive checks. The case 4 history and transitions are excluded before fitting. Fit unweighted least squares in m³/h, initializing nonlinear power fits with a training-only log regression. Each fold omits a complete development case. All full S curves are positive and increasing on the raw development envelope. The selection criterion is lowest equal-case mean RMSE among admissible fits. The table shows pooled omitted predictions except the final column. Errors are in m³/h.

| Predictor and form | Pooled R² | MAE | RMSE | Mean case RMSE |
|---|---:|---:|---:|---:|
| S linear | .99745 | 2.720 | 3.348 | 3.123 |
| S quadratic | .98608 | 6.385 | 7.828 | 7.009 |
| S power | .99821 | 2.148 | 2.804 | 2.628 |
| S offset cube root | .94287 | 14.148 | 15.859 | 14.845 |
| F offset cube root | .99690 | 2.967 | 3.693 | 3.470 |

**Q(S) = 412.622691 S^1.06332287 m³/h**. Training R² = .99851 and RMSE = 2.560. The independent linear estimate is −16.284 + 427.353 S with training RMSE 2.627. Both fits have two parameters. The power form improves grouped errors, is nearly linear, and avoids a negative intercept. The third quadratic coefficient brings no predictive benefit. This is an empirical proxy. The evaluator rejects nonfinite inputs and values outside 0.434–0.916. Observed bands are 0.434–0.492, 0.561–0.618, 0.662–0.722 and 0.865–0.916. Predictions across gaps have weak support. Do not extrapolate to fan-off conditions.

Cases 1 and 5 test endpoint extrapolation in their folds. Cases 2 and 3 test gaps. Q(S) improves RMSE in cases 1–3 and trails Q(F) in case 5 (2.653 versus 2.579). The four development groups support switching for this study. Serial observations and model selection on these folds limit generalization. Prediction minus measurement has mean +0.030 and case means −1.65, +1.84, −0.84 and +0.39. Correlations with P and inlet are +0.429 and +0.129 pooled. Within cases, the P correlation varies from −0.105 to +0.891 while the inlet correlation remains below 0.10 in magnitude. Case, workload and imposed settings are coupled. Retain one input and investigate high-load discrepancies with independently varied conditions.

[Paired curves and case means](../results/setpoint/airflow.pdf) · [residuals](../results/setpoint/residuals.pdf) · [grouped comparison](../results/setpoint/validation.pdf) · [model and provenance](../results/setpoint/model.json) · [metrics](../results/setpoint/metrics.csv) · [fold fits](../results/setpoint/folds.csv) · [paired records](../results/setpoint/paired.csv)

## Differential pressure

The [paper](../paper.pdf) describes 0–100 Pa control on pp. 8–9, yet Table 2 on p. 10 labels 2, 4, 6, 8 and 10 as kPa. [CASES.csv](../data/raw/CASES.csv) also labels them kPa. Even 2 kPa would mean 2000 Pa, outside that range. The development SA3 means are 2.000, 4.000, 5.998 and 10.005 Pa. These support a possible labeling error, pending confirmation. Preserve dp_setpoint_kPa verbatim and use only measured SA3 for regressions. No implicit unit correction or pressure input.

| Descriptive fit, Q in m³/h | Pooled omitted RMSE (Pa) |
|---|---:|
| −0.0015536 Q + 0.0000795512 Q² | 0.551 |
| −6.3586 + 18.0672 S | 0.647 |
| 0.6715 + 13.2785 F | 1.029 |

The resistance fit increases over 169–373 m³/h but the negative linear coefficient conflicts with a passive low-flow resistance interpretation. The readings form pressure-controlled bands. Treat these fits as diagnostics. Establish tap locations, static versus total pressure, sign, chassis losses, parallel paths and bypass before comparing a representative server to the rack. Pressure drops across parallel branches are not divided by nine. [Plots](../results/setpoint/pressure.pdf) · [folds and coefficients](../results/setpoint/pressure.csv)

## PCE and future work

Reused normalized Legendre basis and ordinary and sign-constrained solvers, fitting scaling only on each training fold. Report fixed degrees separately. Nested degree selection with four groups could leave only two training cases and fewer than ten rows for a quadratic. No holdout scoring. On 15 development rows, design condition numbers are 4.87 and 821.84 at degrees 1 and 2. Quadratic fold conditioning reaches 7878. Pooled omitted RMSEs in °C are 6.97 and **992.66** ordinary, 6.59 and 3.22 constrained. The ordinary quadratic is unusable despite full rank. The constrained score is exploratory. The small correlated design provides no certification of physical derivative signs. [Design diagnostics](../results/setpoint/design.csv) · [predictions](../results/setpoint/pce_predictions.csv) · [metrics](../results/setpoint/pce_metrics.csv)

1. Future simulator outputs T_max and Δp_CFD from P, T_inlet, Q(S) and physical parameters θ. Under provisional equal flow and no bypass, Q_server = Q(S)/9 in m³/h and u_inlet = Q(S)/(9 × 3600 × A_inlet) in m/s for one server's clear area in m². Validate area, flow sharing, power split, sensor proxy and heat pathways. Refit mappings within development folds. No CFD implementation here.
2. Follow verification, variant studies, calibration and reserved validation before production synthesis. The [synthetic schema](../configs/twin.json) requires per-CPU powers and temperatures, flow, velocity, temperatures, pressure, quality metrics and provenance. No predicted F dependency.
3. Fit ordinary and physics-informed PCE on P, T_inlet, S. Test nonnegative P and inlet derivatives and nonpositive S derivative against verified CFD. Global sensitivity is three-dimensional. Online uncertainty propagation is one-dimensional over T_inlet at deterministic P and S.
4. Follow the [cooling-only architecture](workload.md). Minimize S at external P and inlet conditions subject to a thermal risk constraint. Direct control remains a simulation assumption.

## Change and archive map

- New configs/twin.json, src/thermal_twin/setpoint.py and setpoint_plots.py, tests/test_setpoint.py, data/derived/setpoint and results/setpoint. Updated configs/data_config.py, CLI and shared airflow fitting helpers. The [validation protocol](validation.md), [register](decisions.md), README files and AGENTS.md point to S.
- The existing data, audit, preprocessing, experimental, inputs, input_models, physics, physics_validation, monotonic_pce and companion plot modules explicitly retain LEGACY_INPUT_COLUMNS for Stage I. Their tests, conftest and scripts/review_preprocessing.py use the same historical contract. Existing configs for preprocessing, inputs and scenario JSON, physics and PCE, scripts for evidence, fitting and review, raw and processed CSVs and earlier derived tables stay historical. Prior audit, preprocessing, inputs, inputs_example_scenario, physics, physics_training_review, monotonic_pce, airflow and relationships results, models and figures remain intact. Historical CLI commands can regenerate those results and should be run separately from the active release.
- The original audit, Stage I notes and original slides document the previous formulation. presentation/extend_setpoint.py reuses the insertion helper in extend_relationships.py. Slides 5h–5l update the [cumulative deck](../presentation/pdf/heatwise-thermal-twin-shortened.pdf). For a clean reconstruction run the airflow, relationships and setpoint presentation scripts in sequence.
