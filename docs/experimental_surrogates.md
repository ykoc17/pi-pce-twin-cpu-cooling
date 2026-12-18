# Experimental validation of the frozen digital twin

**Conditional support for educational demonstrations.** Retain PI-PCE as primary and standard PCE as the controlled comparison. The two frozen cubics give identical predictions. The largest discrepancy arises in the physical prediction chain.

## Scope and observations

The [Prompt 13 primary archive](../results/validation_v1/primary.csv) supplies measured window means of total power across 18 CPUs, inlet temperature and measured actuator fraction, plus the original M1 predictions using Q(S). The cubics directly evaluate these same three inputs. No measured-flow diagnostic, recalibration, refitting, sample addition or model selection entered this comparison. The archive digest and M1 configuration were checked against the [surrogate freeze](surrogate_freeze.md).

The four correlated windows come from one previously reserved experiment, Case 4. This reuses the [physical validation evidence](validation_v1.md). It adds no independent case. The experimental peak is the maximum of 18 on-die window means. The CFD target is the hotter of two solid peaks in a representative server.

| Window | P W | Inlet °C | S | Measured °C | M1 °C | Standard °C | PI °C | CFD error K | Approx. K | Total K |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ss_0014 | 1711.96 | 45.000 | .78446 | 94.000 | 104.810 | 104.694 | 104.694 | +10.810 | −0.116 | +10.694 |
| ss_0015 | 1317.00 | 45.000 | .79378 | 88.778 | 90.789 | 90.753 | 90.753 | +2.012 | −0.036 | +1.975 |
| ss_0016 | 1030.40 | 45.007 | .79967 | 80.733 | 80.724 | 80.727 | 80.727 | −0.010 | +0.003 | −0.006 |
| ss_0017 | 388.68 | 44.982 | .81839 | 57.818 | 58.329 | 58.356 | 58.356 | +0.511 | +0.027 | +0.538 |

All four inputs lie within the frozen rectangular domain. Windows 14 and 17 lie outside the experimental development convex hull. They therefore involve experimental extrapolation within the synthetic box. The evaluator flags offending coordinates and withholds predictions outside the box without clipping. [Full precision results](../results/experimental_surrogates/M1-A-cubic-v1/windows.csv) retain times, classifications, CFD run IDs and separate error columns.

For each cubic, signed errors satisfy
`T_PCE − T_exp = (T_CFD − T_exp) + (T_PCE − T_CFD)`
within 1e−12 K before rounding. Absolute values allow cancellation before aggregation, and squared errors contain a cross term. MAE and RMSE therefore generally do not add. The small reduction in total RMSE reflects partial cancellation, primarily at window 14. It gives no evidence that either surrogate corrects the physics.

## Metrics

Each window has equal weight. Bias is prediction minus reference. Under is the maximum positive shortfall, floored at zero. nRMSE divides RMSE by the within-group reference range. R² is descriptive for four variable observations only, following the original rule. Blank statistics are undefined or withheld. Each cubic has the same [separately computed scores](../results/experimental_surrogates/M1-A-cubic-v1/metrics.csv). Errors are in K.

| Group | Prediction / reference | R² | MAE | RMSE | nRMSE % | Bias | Max abs. | Under |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| All 4 | M1 / measured | .84166 | 3.335 | 5.504 | 15.21 | +3.331 | 10.810 | .010 |
| | Either cubic / measured | .84508 | 3.303 | 5.444 | 15.05 | +3.300 | 10.694 | .006 |
| | Either cubic / M1 | .99999 | .046 | .062 | .134 | −.031 | .116 | .116 |
| No apparent throttling, 3 | M1 / measured | — | .844 | 1.198 | 3.87 | +.838 | 2.012 | .010 |
| | Either cubic / measured | — | .840 | 1.182 | 3.82 | +.836 | 1.975 | .006 |
| | Either cubic / M1 | — | .022 | .026 | .081 | −.002 | .036 | .036 |
| Suspected, 1 | M1 / measured | — | 10.810 | 10.810 | — | +10.810 | 10.810 | 0 |
| | Either cubic / measured | — | 10.694 | 10.694 | — | +10.694 | 10.694 | 0 |
| | Either cubic / M1 | — | .116 | .116 | — | −.116 | .116 | .116 |

No strong or indeterminate windows occurred. The suspected window is a prescribed-power diagnostic. The twin cannot predict changes in power due to throttling or recovery, and this one observation cannot isolate the cause of the miss.

## Implications

- The M1 discrepancy includes mapping, physical assumptions, numerics and the sensor-to-solid comparison. Approximation RMSE is about 1.1% of M1 experimental RMSE overall and 2.2% on the three screen-negative windows. These ratios are descriptive, not variance fractions.
- Together with [independent synthetic validation](independent.md), this supports 50 training solves for research emulation of M1. It establishes no minimum. Both cubics already satisfied the sampled sign checks. Constraints produced no measured improvement in physical consistency or accuracy. Co-varying inputs in one case cannot establish global monotonicity.
- Both cubics overpredicted the two hottest windows. The sole observed shortfall was 0.0062 K at 80.73 °C. Sparse observations near one inlet temperature cannot bound future underprediction. The 94 °C screen is not a safety limit. No near-limit accuracy claim is possible.
- For teaching, supply P and inlet externally and vary only S inside the domain. Include an explicit uncertainty margin below an externally specified thermal limit. Treat illustrative margins as scenarios. Engineering limits, independent hot-condition data and one-sided uncertainty evidence are needed to justify a numerical margin. No operational certification follows.

[Parity](../results/experimental_surrogates/M1-A-cubic-v1/parity.pdf) · [Predictions and residuals](../results/experimental_surrogates/M1-A-cubic-v1/case4.pdf) · [Signed components](../results/experimental_surrogates/M1-A-cubic-v1/decomposition.pdf) · [Underprediction](../results/experimental_surrogates/M1-A-cubic-v1/underprediction.pdf)

Replay from the project root using `python -m thermal_twin.experimental_surrogates` and `python -m pytest -q tests/test_experimental_surrogates.py`. No solver execution is required.
