# CPU power sharing in the representative passage

**Recommendation for manual review.** Retain M1 equal sharing for the next physical study. M3 is a credible in-range alternative for socket power prediction. Its effect on the modeled peak is small compared with the remaining temperature discrepancy. A constant offset improves one temperature contrast while worsening the primary grouped power error. Avoid using it to compensate for missing physics.

## Development evidence

The [Stage I investigation](relationships.md) defined the CPU1 power share as the sum of nine CPU1 window means divided by total power P across 18 CPUs. This gives the correct power weighting even when individual servers draw different totals. Per-server shares are computed separately. Power is in W. Row identities, cases and operating periods are preserved in [windows](../results/power_split/windows.csv). [Servers](../results/power_split/servers.csv) retains each of the 135 paired server observations. The analysis cross-checks the individual temperature and power columns against the frozen development release. Only cases 1, 2, 3 and 5 enter this study. No reserved measurements were opened in this task.

We reused the [Prompt 04.75 screen](workload.md) unchanged. It uses persistence at 94 °C over at least half the interval plus paired frequency and power deficits for strong evidence. The strongest socket finding governs the window. Screening can select on power itself. There is no confirmed throttle flag, and a negative screen cannot guarantee normal operation. These labels are retrospective diagnostics only.

| Window classification | Windows | Mean α | Mean CPU1 / CPU2 (W) | CPU1 minus CPU2 clock (GHz) | Mean within-window SD of server shares (percentage points) |
|---|---:|---:|---:|---:|---:|
| No apparent evidence | 10 | 50.96% | 51.78 / 50.75 | −0.030 | 2.12 |
| Suspected | 2 | 53.25% | 96.60 / 85.11 | +0.053 | 2.38 |
| Strong | 3 | 60.87% | 106.57 / 68.56 | +0.349 | 3.99 |

Across all 15 windows the average share is 53.25%. In the three strong windows CPU2 is near the temperature plateau, draws less power and runs at a lower clock. It would be misleading to carry this imbalance into normal cooling as a fixed upstream bias. These data cannot distinguish throttling from other causes or separate thermal stress from high power. Every flagged window is above the screened power range.

In the ten screen-negative windows CPU1 shares span 49.59–52.78% by window and 45.03–57.09% by individual server. The server total ranges from 88.0% to 109.2% of P/9. Position means cannot reproduce this heterogeneity. CPU2 has the higher mean temperature in every retained window. Hardware confirmation that the original CPU1 label corresponds to the upstream solid is still needed. The dictionary identifies position numbers without establishing direction. All position errors assume CPU1 upstream and CPU2 downstream.

![Power shares and server scatter](../results/power_split/shares.png)

The share averages 52.65%, 50.56% and 49.82% in the three observed power bands (385–386, 1,010–1,045 and 1,317–1,327 W, rounded). Pearson correlation with P changes from +0.38 across all windows to −0.95 after screening. In the retained set the share correlates with the rack peak at −0.92, falling to +0.05 after removing a linear P trend from both variables. Residual associations with inlet temperature (+0.54), measured flow (+0.72) and the CPU2 minus CPU1 thermal gap (−0.71) remain. Removing the single retained case 5 observation reduces the flow association to +0.43. See [thermal associations](../results/power_split/thermal.csv). Cases combine fan and temperature settings, and the gap responds to heat allocation itself. These ten windows do not resolve a causal thermal correction. Neither measured temperatures nor clock differences are available as independent deployment inputs.

## Candidate estimation

Use one vote per window. Each CFD case retains the original inputs P, inlet temperature and S, the same serialized Q(S), and M1 fin and material parameters. The only modified source powers are αP/9 and (1−α)P/9, divided by the respective verified mesh volumes. The [frozen study fit](../configs/cfd/power_split.json) stores the full-precision values and training IDs.

| Variant | CPU1 fraction | Estimated coefficients | Interpretation |
|---|---|---:|---|
| M1 | 0.5 | 0 | Symmetric nominal socket powers |
| M2 | 0.5096201 | 1 | Unweighted mean of screened window shares |
| M3 | 0.5379175 − 0.0000306666 P | 2 | Least-squares share, slope in W⁻¹ |
| measured_split | Observed share of that window | — | Retrospective diagnostic reproducing mean watts at each position |

The pipeline rejects M2/M3 outside the observed 384.735294118–1326.76923077 W range. The gaps between clusters remain sparsely supported. M3 does not use a workload signal. Measured sharing is explicitly blocked from production train and test partitions. No parameters were estimated from CFD temperature errors.

### Grouped power prediction

Each fold excludes an entire experimental case before estimating both the mean and the slope. All servers and timestamps of a case stay together. The primary metric is the unweighted mean of the four case RMSEs in representative socket watts. At fixed P, CPU2 errors are the negatives of CPU1 errors. Counting both would duplicate evidence.

| Model | Case 1 | Case 2 | Case 3 | Case 5 | Mean case RMSE (W) | Pooled RMSE (W) |
|---|---:|---:|---:|---:|---:|---:|
| M1 | 0.714 | 0.773 | 0.729 | 1.627 | 0.961 | 0.870 |
| M2 | 1.287 | 1.429 | 0.825 | 0.586 | 1.032 | 1.161 |
| M3 | 0.317 | 0.496 | 0.478 | 1.006 | 0.574 | 0.523 |

M3 improves on M1 in all four folds. The fitted slope remains negative in every fold. The case 2 endpoints fall just outside their fold's P range and are [explicitly flagged](../results/power_split/primary_predictions.csv) diagnostic extrapolations. The screened constant improves share RMSE but sacrifices accuracy in watts at higher P. See [scores](../results/power_split/scores.csv) and [fold parameters](../results/power_split/primary_fits.json).

Dropping even intermittent 94 °C samples leaves eight windows, with mean case errors of 1.016, 0.915 and 0.519 W for M1, M2 and M3. As a second check, exclude the entire 700–1,200 W middle band and each predicted case from training. [Middle-band interpolation](../results/power_split/middle_band.csv) gives RMSEs of 0.864, 0.969 and 0.633 W over four windows. These checks support a provisional P dependence. They do not establish continuous high-load behavior.

![Grouped errors](../results/power_split/folds.png)

## Matched OpenFOAM comparisons

We chose one development point per power band with no sampled 94 °C event. Two reproduce the existing [M1](M1.md) comparisons. The third adds a high-power screen-negative case. We used the coarse grid for paired sensitivity and repeated the middle point on medium. Each row uses the same measured S mapping and airflow for all variants. The full-development fits are fixed here. These are descriptive comparisons within development, separate from the omitted-case socket power predictions. A future validation fold must refit the airflow and sharing models inside its training cases.

| Window | P (W) | Inlet (°C) | S | Observed CPU1 share | Measured rack peak (°C) | M1 peak | M2 peak | M3 peak | Measured split peak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ss_0008 | 384.74 | 35.01 | 0.6074 | 52.78% | 50.35 | 45.05 | 44.99 | 44.89 | 44.88 |
| ss_0012 | 1,045.27 | 45.00 | 0.6883 | 50.36% | 84.86 | 70.15 | 69.99 | 70.05 | 70.09 |
| ss_0006 | 1,326.77 | 35.00 | 0.5835 | 49.59% | 92.00 | 70.59 | 70.38 | 70.65 | 70.67 |

Position errors compare each modeled solid peak with the arithmetic mean of the nine corresponding on-die window averages. The gap is CPU2 minus CPU1. The representative maximum is compared separately with the larger position mean and the maximum of all 18 on-die averages. The latter exceeds the larger position mean by 2.68–4.57 K at these points. The distinction accounts for part of the mismatch. It cannot explain the large negative position errors. The model omits server-level heterogeneity and the sensor-to-solid temperature relation remains uncalibrated.

| Coarse model | CPU1 MAE (K) | CPU2 MAE (K) | Gap MAE (K) | Rack maximum MAE (K) |
|---|---:|---:|---:|---:|
| M1 | 12.07 | 10.44 | 1.63 | 13.81 |
| M2 | 11.78 | 10.58 | 1.20 | 13.95 |
| M3 | 11.93 | 10.51 | 1.43 | 13.88 |
| Measured split | 11.97 | 10.49 | 1.48 | 13.86 |

The [comparison table](../results/power_split/comparison.csv) contains individual signed errors, cell peaks, mean temperatures, power, mesh, run ID and conservation checks. [Aggregate errors](../results/power_split/temperature_errors.csv) give each coarse window one vote. Case 2 contributes two windows. These are descriptive figures and differences of hundredths of a kelvin have little decision value.

![Development errors](../results/power_split/errors.png)

Moving one percentage point of server power to CPU1 changes the coarse peak by about −0.062, −0.173 and −0.213 K in ascending power order. The gap changes by −0.188, −0.499 and −0.655 K. These are local secants from M1 to M2. Reducing the downstream source cools the hottest socket, partly offset by warmer air from upstream. A switch of the hottest socket or a different physical closure could change the response. No global sensitivity law is assumed.

The measured share changes the coarse maximum by at most 0.1731 K. M2 improves the gap by increasing upstream power even at the high point where the measured upstream share is below half. This is poor evidence for adopting a universal offset. At ss_0012 the medium M1, M2 and M3 peaks are 70.185, 70.018 and 70.083 °C. The corresponding M2 and M3 shifts differ from their coarse values by less than 0.002 K. This paired check covers one window and cannot certify grid independence.

Across all 16 matched records the maximum absolute mass and energy imbalance fractions were below 8 × 10⁻¹⁰ and 1.3 × 10⁻⁹ respectively. Every region closed within 1.6 × 10⁻⁷ W. The largest initial residual over the final 100 active steps was below 3.5 × 10⁻⁸. The measured-split medium peak was 70.123 °C. All records passed the M1 pipeline checks.

![Matched temperature changes](../results/power_split/shifts.png)

## Reproduction and safeguards

Use the [M1 Linux and OpenCFD environment](M1.md). Run from the repository root with the archived M1 development evidence in place.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m thermal_twin.power_split
python -m thermal_twin.split_study
python -m thermal_twin.split_report
python -m pytest -q tests/test_power_split.py tests/test_cfd_pipeline.py tests/test_m0.py tests/test_m1.py tests/test_verification.py
```

[Estimation](../src/thermal_twin/power_split.py) records [file hashes](../results/power_split/provenance.json), cross-validation predictions and parameter support. [Study execution](../src/thermal_twin/split_study.py) uses the existing pipeline with two local workers, preserving the previous M1 cases. Select variant="M2" or variant="M3" with the same P_W, T_inlet_C and S_fraction interface. Only the diagnostic variant measured_split takes physical={"measured_alpha":...}. Within this study it receives observed position shares and the canonical total P. The measured information cannot enter a regular M1, M2 or M3 job.

The constant-property flow is independent of CPU heating. Its disabled energy pass retains the original equal sources for cache reuse. Only the active coupled energy pass uses the selected allocation. It writes the two source densities and both integrated powers independently. The [run records](../results/power_split/runs/) preserve simulation identifiers, hashes, solver details, injected watts and acceptance metrics. An early attempt retained an equal-power output label on unequal runs. Those attempts were superseded after correcting the metadata. The study checks labels before exporting results. No historical run data were deleted.

Retain the M1 reference and recheck sensitivity after changes to heat exchange, thermal contact, power forecasts or the observation model. The least complex choice for predicting total peak temperature at this stage remains equal power. M3 is more useful if position-specific power is itself required. No final calibration, safety threshold selection or production sampling was undertaken.
