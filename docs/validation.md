# Experimental validation protocol v2 · measured S

Freeze this [case assignment](../configs/experiments/validation.json) before fitting empirical mappings, selecting physical models or calibrating CFD. It applies to the full case histories as well as accepted windows. The reserved case tests an intermediate fan setting near 45 °C with both lower and higher fan bands retained for development. It preserves four development groups and four validation windows. No model scores were used in this choice.

| Partition | Cases and accepted counts | P (W) | T_inlet (°C) | S (fraction) |
|---|---|---:|---:|---:|
| Development, 15 windows | 1 (4), 2 (4), 3 (5), 5 (2) | 384.735–1786.226 | 25.000–45.056 | 0.435091–0.902143 |
| Final held-out, 4 windows | 4 (4) | 388.682–1711.958 | 44.982–45.007 | 0.784458–0.818386 |

These are window-mean extrema. The development S bands are 0.435091–0.471889, 0.572500–0.607397, 0.674667–0.713946 and 0.882968–0.902143. Each validation point falls in a gap. All are marginal interpolations in the development min/max box. Using the three-dimensional convex hull of development means, ss_0015 and ss_0016 are joint interpolations. ss_0014 and ss_0017 require joint extrapolation. See the [point classifications](../results/setpoint/coverage.csv). The hull is a geometric diagnostic sensitive to sparse sampling and sensor variation. It establishes neither dense coverage nor feasibility.

## Separation rules

1. Reuse the original windows without reselection. Keep the [existing thresholds](../configs/preprocessing_config.py) fixed. Within each case, the selector segments input plateaus, discards 20 minutes and checks all 18 sensors locally and globally for at least 30 retained minutes. One longest passing interval per candidate is eligible. No learning across groups, interpolation or imputation. The regression test repeats selection without case 4 and compares all development fields except renumbered IDs. Never revise these criteria in response to reserved outcomes.
2. Start development with `from thermal_twin.setpoint import load_development` and call `load_development()` from the repository root. This reader opens only the development CSV and checks the case set. Do not glob derived files. If raw access is required, filter by the training case allowlist before calculating statistics and join by exact case and accepted times. Exclude unlabeled transitions. Keep every time sample, CPU and replicate of a case together.
3. For each inner fold, withhold one of 1, 2, 3, 5 and fit on the other three. Re-estimate airflow, power sharing, auxiliary load, preprocessing transforms, scaling, design bounds learned from data, sensor corrections and calibration parameters inside each training fold. Only fixed independent engineering specifications can be shared. Generate any fold-dependent synthetic labels from that fold's frozen simulator. Record input hashes, fit case IDs, settings and version per fold. Assess support relative to that fold's training points.
4. Choose variants and hyperparameters by development case-wise errors and predeclared physical checks. Use equal-case mean RMSE as the primary development comparison. Document numerical acceptance criteria and application-specific error limits before initiating CFD studies. Refit the chosen pipeline using the four development cases and freeze mappings, simulator, surrogate, uncertainty rules and scoring code before opening validation measurements.
5. Predict case 4 from P, T_inlet and measured S only. Do not supply measured airflow, power split, meter residual, temperatures or hottest identity. Score the frozen pipeline once. Report all four signed errors (prediction minus target), bias, MAE, RMSE and worst underprediction in °C with support flags. Distinguish CFD versus measurements, surrogate versus measurements and surrogate versus independent synthetic tests. Report failures and retain difficult windows.
6. Case 4 was visible to historical analyses and this reproduction. Separation is prospective for new model decisions, enforced by file separation, tests and review rather than access controls. Four windows in one group cannot quantify performance across all settings. Any revision based on final errors retires this holdout for confirmatory claims. Use new experiments for independent confirmation. Label any later all-case fit separately.

## Workload feasibility screen

The [screen](workload.md) uses development-only criteria and preserves every window. The screened subset changes neither partition membership nor validation authority. Three reserved candidates remain unscored. Do not use the screen as a hardware threshold or select a mapping from reserved results.

## Physical validation status

Case 4 was released for the [frozen M1 v1 physical gate](validation_v1.md) after the [snapshot](../configs/cfd/validation_v1.json). The earlier requirement to freeze the surrogate before accessing Case 4 was superseded for this gate by the decision to validate CFD before generating synthetic data. No surrogate has been fitted or frozen. Maintain the case exclusion for all training and design choices. Any later experimental surrogate comparison on Case 4 reuses these observations. Reserve fresh experiments for independent confirmation of changes.
