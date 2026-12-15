> Historical Stage I analysis. The [measured S migration](setpoint.md) supersedes the input contract and fan mapping.

# Development study of fan control and server power

**Scope.** The [frozen split](../configs/experiments/validation.json) permits cases 1, 2, 3 and 5. Case 4 and unlabeled transitions were excluded before estimation. P is total CPU power in watts across nine servers. The twin still takes P, measured inlet temperature and raw F. S, airflow, thermal indicators and power shares do not become additional twin inputs.

The [dictionary](../data/raw/DATA_DICTIONARY.csv) distinguishes the meter, individual CPUs, venturi flow and derived air-side heat. Use all 999 labeled five-minute development records for the fan relationship and the 15 accepted development windows for the steady power regressions. Each window has one vote regardless of its duration. Keep all samples and servers of an experimental case together. Each omitted-case prediction refits on the other three groups. Report pooled R², MAE and RMSE and the unweighted mean of four case RMSEs. Errors are predictions minus measurements. These four groups support comparison, with limited evidence for transfer. Refitting inside future outer folds remains necessary.

## 1. Logged fan setpoint

The [setpoint figure](../results/relationships/setpoint.pdf) shows the recorded fraction S (tunnel_fan_setpoint_fraction, observed 0.434–0.916) against F (tunnel_fan_power_raw, unit unverified). Both fields have low-confidence descriptions. All records had valid pairs. Fit least squares in the original response scale. The power-law estimate uses nonlinear least squares with a training-only log-linear initialization.

| Candidate | R² | MAE | RMSE | Mean case RMSE |
|---|---:|---:|---:|---:|
| Linear | .673 | .07284 | .08873 | .07894 |
| Quadratic | .603 | .06139 | .09775 | .07023 |
| Power law | .993 | .01057 | .01306 | .01258 |
| Offset cube root | .998 | .00628 | .00767 | .00767 |

**S = −0.121045 + 1.133395 F^(1/3)** gives the lowest mean case RMSE, about 0.77 percentage points. The positive slope in cube-root coordinates and endpoint estimates 0.438 and 0.916 imply bounded monotone predictions on 0.120–0.766. Measured bands are 0.120–0.145, 0.213–0.266, 0.338–0.391 and 0.677–0.766. Omitting either extreme tests extrapolation. Fold biases range from −0.00487 to +0.00554, largest absolute individual error 0.02627. Predictions across gaps require caution. Five-minute values cannot establish actuator dynamics, latency, hysteresis or the flow obtained by issuing a command. Use the association offline. Verify controller semantics and perform independent command-response trials before control use.

## 2. Two CPUs in a representative server

For each server j, compute α_j = P1_j / (P1_j + P2_j). The representative α = Σ P1_j / P is weighted by server CPU power. Thus α P/9 and (1−α) P/9 equal the respective mean socket powers across servers and conserve P/9. Calculate ratios from interval-mean watts for the steady analysis. The convention CPU 1 versus CPU 2 needs confirmation against physical upstream/downstream locations.

The [raw table](../results/relationships/raw_diagnostics.csv) contains 8,976 valid server pairs. Fifteen case 5 timestamps lack both server 8 channels. Retain the eight other shares there and leave representative α missing. All 984 complete timestamps reconcile to reported P. All steady windows have complete measurements. Representative α ranges from 0.4959 to 0.6254 (mean 0.53248, median 0.52244). Individual server window shares span 0.4503–0.7051. The [range plot](../results/relationships/split.pdf) shows heterogeneity hidden by averaging.

| Candidate | Pooled R² | MAE in α | RMSE in α | Mean case RMSE | Socket RMSE (W) |
|---|---:|---:|---:|---:|---:|
| Equal, 0.5 | −.640 | .0335 | .0520 | .0463 | 8.84 |
| Constant, training mean | −.010 | .0318 | .0408 | .0367 | 6.72 |
| Linear P | .098 | .0333 | .0386 | .0376 | 6.23 |
| Quadratic P | −.431 | .0311 | .0486 | .0500 | 9.03 |
| P and inlet °C | .055 | .0340 | .0395 | .0379 | 6.20 |
| P and measured Q | .136 | .0327 | .0377 | .0355 | 5.81 |
| P and CPU 2 temperature | −.115 | .0350 | .0429 | .0449 | 7.31 |
| P and frequency gap | .911 | .0105 | .0121 | .0122 | 1.90 |

The descriptive line α = 0.492502 + 0.0000348133 P slightly improves pooled socket error but loses to the constant on mean case share error. Socket error equals share error times P/9 in magnitude. The measured-Q comparison uses venturi observations unavailable at inference. Its small gain over constant α needs testing with independently predicted airflow before transfer.

**Thermal feedback.** The [diagnostic plot](../results/relationships/thermal_diagnostics.pdf) compares the nine-socket mean CPU 2 temperature and mean CPU 1 minus CPU 2 frequency in GHz. Dictionary frequency group assignments are inferred. There is no confirmed throttling indicator. In ss_0001, ss_0005 and ss_0009, mean CPU 2 temperature is about 94 °C, the CPU 1 frequency advantage is 0.30–0.44 GHz and α reaches 0.597–0.625. In ss_0018, a similarly high workload at higher flow, the gap is 0.049 GHz and α is 0.522. This pattern is consistent with differential throttling but also confounded by workload, cooling and server controls.

As a post hoc influence check only, removing windows with CPU 2 mean ≥94 °C reduces the α–frequency correlation from .943 to .274. The α correlations with P, inlet and flow change from .381, −.075 and −.171 to −.242, .324 and .336. This screen is neither a throttle classifier nor a change to the training set. Thermal state and frequency are operating outcomes, potentially creating circular predictions. Keep equal and empirical constant splits as CFD comparison variants, with a higher-skew sensitivity case near 0.62 if useful. Leave the final allocation open. Avoid a deterministic throttle correction or added frequency input.

## 3. Electrical residual and air-side heat

A = total_server_power_W − total_cpu_power_W estimates non-CPU electrical demand plus conversion losses and meter/reporting discrepancies. Across the 15 windows it spans 283.74–1226.48 W with a mean of 890.45 W for all nine servers. P spans 384.735–1786.226 W. Shared measurement error in P enters A with opposite sign. The residual cannot identify individual component powers.

| Electrical candidate | R² | MAE (W) | RMSE (W) | Mean case RMSE (W) |
|---|---:|---:|---:|---:|
| Training mean | −.021 | 240.95 | 324.06 | 315.54 |
| Proportional | .882 | 86.99 | 110.24 | 108.56 |
| Linear with intercept | .890 | 95.29 | 106.50 | 104.12 |
| Quadratic | .938 | 57.46 | 80.00 | 69.52 |

Compare A = 95.638 + 0.692066 P and A = −216.023 + 1.468233 P − 0.000382246 P² as electrical scenarios only. The quadratic is positive and increasing over the observed P envelope, with a nonphysical negative intercept at zero. Its largest omitted error is 210 W. Case 3 has mean overprediction 83 W and RMSE 116 W. Sparse load levels limit confidence between clusters.

**Balance check.** The [electrical figure](../results/relationships/electrical.pdf) compares A with calc_air_heat_server_side_W minus P. The latter assumes all CPU power enters the measured air stream and uses a derived air-side quantity of medium confidence. It averages 529 W and ranges from 8 to 822 W. Meter power exceeds calculated air-side heat by 208–557 W in every window. The discrepancy may involve different system boundaries, bypass, other heat paths, conversion losses, flow or temperature error and incomplete settling. It cannot establish an auxiliary-to-air fraction. See the supplied [paper](../paper.pdf), Fig. 9, for the distinct electrical and cooling quantities.

For subsequent CFD studies compare a CPU-only diagnostic baseline with distributed auxiliary sources, varying location and the fraction entering the modeled air. If equal sharing is justified, the illustrative per-server source is η A/9 before depth scaling. Account separately for all remaining heat paths. Avoid double counting CPU power or injecting tunnel fan demand. Neither η, spatial distribution, nor a final electrical curve is selected. Require independent energy-balance evidence and development-only checks before calibration.

## Reproduce and inspect

Activate the Linux environment and run from the project root.

```bash
python -m thermal_twin.relationships
python -m pytest -q
```

```python
from thermal_twin.relationships import fan_setpoint_fraction, auxiliary_electrical_candidate_W

s = fan_setpoint_fraction(0.35)
a = auxiliary_electrical_candidate_W(1200, candidate="linear")
```

The electrical helper requires an explicit linear or quadratic scenario and returns nine-server watts. Both helpers reject extrapolation and nonfinite inputs. No fitted α rule or heat conversion is exposed.

- [Derived steady table](../data/derived/development_relationships.csv) preserves original measurements and identifiers. Estimated setpoints use the full development fit. Use [omitted predictions](../results/relationships/predictions.csv) for error analysis.
- [Model metadata](../results/relationships/models.json), [fit, fold and pooled scores](../results/relationships/metrics.csv), [descriptive statistics](../results/relationships/statistics.csv), [correlations](../results/relationships/correlations.csv) and [thermal sensitivity](../results/relationships/thermal_sensitivity.csv).
- [Omitted-case residuals](../results/relationships/omitted_case_errors.pdf) and [extended presentation](../presentation/pdf/heatwise-thermal-twin-shortened.pdf). The one-time insertion script is presentation/extend_relationships.py.
