# Stage A standard polynomial chaos surrogate

**Provisional selection.** Use the unregularized cubic as the standard baseline for comparison with PI-PCE. It predicts the hotter of the two frozen M1 CPU solid peaks in °C. Only the [50-row synthetic training release](production_v1.md) provides labels. The model has no workload input, physical inequality constraint or thermal cutoff. No extra CFD was run. No experimental or synthetic test targets were used. The degree and sample count remain open until the joint assessment.

## Reproduce and use

Run from the repository root in the pinned Linux environment. Neither fitting nor inference requires running OpenFOAM.

```bash
python -m thermal_twin.pce_study A
python -m thermal_twin.pce_report A
python -m pytest -q tests/test_standard_pce.py
```

```python
from thermal_twin.standard_pce import StandardPCE

model = StandardPCE.load("results/standard_pce/A/provisional.json")
x = [[1200., 35., 0.70]]  # total W, inlet degrees Celsius, fraction
temperature_C = model.predict(x)
gradient = model.gradient(x)  # K/W, K/K, K per unit fraction
mean_C, variance_K2 = model.mean(), model.variance()
```

The [model file](../results/standard_pce/A/provisional.json) records input order, target, bounds, polynomial indices, coefficients, solver, release and split hashes, model identity, diagnostics and selection status. The [core API](../src/thermal_twin/standard_pce.py) also provides standardize, basis, indices, terms and fit. Inputs outside the reference box are rejected. The generic normalized basis routine is shared with the historical code. Its experimental fitting, coordinate scaling and raw fan interface do not enter this study.

For any later published prefix, supply its explicit stage letter to the same commands. Results and splits are stage-specific. The [configuration](../configs/experiments/standard_pce.json) sets a search ceiling of six, minimum ratio two, five equal folds, 20 repetitions and seed 160531. The ceiling is never a request to fit all six degrees. At the approved sizes of 50, 75, 100 and 150, the corresponding five-fold training counts are 40, 60, 80 and 120. With these settings the highest comparable degrees would be 3, 3, 4 and 5, subject to rank and stability. No later stage was evaluated.

## Mathematics and checks

Use the approved independent uniform marginals from the Stage A freeze, in P_W, T_inlet_C, S_fraction order. Approximate bounds are [384.7353, 1786.2258], [25, 45.05556] and [0.435091, 0.902143]. The same physical bounds apply to every fit. Never rescale using observed fold extrema. With a and b denoting the endpoints,

$$
\xi_i=2(x_i-a_i)/(b_i-a_i)-1,\qquad
\Psi_\alpha=\prod_{i=1}^{3}\sqrt{2\alpha_i+1}\,L_{\alpha_i}(\xi_i),\qquad
\widehat T=\sum_{|\alpha|_1\le p} c_\alpha\Psi_\alpha.
$$

L denotes the ordinary Legendre polynomial with value one at +1. The factor normalizes against the uniform probability measure. Indices are ordered by total degree then lexicographically. The number of terms is $\binom{p+3}{p}$, giving 4, 10, 20, 35, 56 and 84 for degrees 1 through 6. The physical gradient differentiates the corresponding univariate factor and multiplies by $2/(b_i-a_i)$. A 0.01 increment in S is one percentage point.

The constant term gives the reference mean, **76.4008 °C**. The sum of squares of all other coefficients gives **289.6958 K²** variance. These describe the cubic over the uniform box, not operational probabilities. Tests integrate the tensor basis and both moments with seven-point Gauss–Legendre quadrature per axis. They also check exact polynomial recovery, known physical derivatives, finite differences of the serialized cubic, scaling, refusal of rank-deficient fits and paired split integrity.

Construct the design matrix from basis evaluations and minimize the unweighted squared residual norm using NumPy least squares with SVD and its default numerical rank cutoff. Reject underdetermined, rank-deficient or insufficiently sampled fits. No explicit matrix inversion or regularization is used. Retain all numerically valid prescribed-power labels. See the [complete eligibility ledger](../results/standard_pce/A/eligibility.csv) and [all fits including singular values](../results/standard_pce/A/fits.csv).

## Training-only comparison

The [split plan](../results/pce_splits/A.json) fixes the validation IDs and the ordered training pool for each of 100 splits. Use this same file for PI-PCE, including the same nested prefixes. Every repeat validates each row exactly once. Use only its complementary pool for model development in that split. The [study](../src/thermal_twin/pce_study.py) refuses to replace an incompatible plan. Its full-data design matrix is a deterministic function of inputs and pre-existing bounds, with no learned preprocessing. Only training rows enter each regression.

Screen each degree separately on every actual fit using $r=N_{fit}/N_{basis}\ge 2$. This conservative design heuristic does not guarantee conditioning. Degree 4 would require 70 observations even before splitting. It is rejected at both 50 and 40. Degrees 5 and 6 are also rejected.

| Degree | Terms | Full / CV ratio | Full rank | Full condition | Median / max CV condition | Full RMSE (K) |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 4 | 12.5 / 10 | 4 | 1.01 | 1.19 / 1.35 | 1.694 |
| 2 | 10 | 5 / 4 | 10 | 1.26 | 1.67 / 2.22 | 0.315 |
| 3 | 20 | 2.5 / 2 | 20 | 2.46 | 3.93 / 6.61 | 0.058 |

Every fitted design had full column rank. The cubic full matrix singular values range from 3.779 to 9.301. An independent pivoted QR solve changed its fitted predictions by at most 2.74 × 10⁻¹³ K. The spectrum and agreement give no numerical reason to add regularization. [Conditioning](../results/standard_pce/A/conditioning.pdf) · [Full fits](../results/standard_pce/A/full.csv) · [Training residuals](../results/standard_pce/A/training.csv)

Use prediction minus CFD as signed error. The main scores pool the 1,000 out-of-fold predictions per degree, giving each of 50 rows equal weight across 20 repetitions. Compute R² as one minus SSE divided by centered target sum of squares. Normalize RMSE by the observed training target range 67.32 K and multiply by 100. Maximum underprediction is the nonnegative magnitude of the most negative residual. The repetition SD describes changes under repartitioning. Overlapping fits and repeated rows preclude treating these as independent confidence estimates. Degree selection reuses these scores, so they are development estimates.

| Degree | R² | MAE (K) | RMSE (K) | nRMSE | Bias (K) | Max absolute / under (K) | Repeat RMSE SD (K) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.98673 | 1.477 | 1.962 | 2.915% | −0.0284 | 6.741 / 6.741 | 0.0937 |
| 2 | 0.99913 | 0.363 | 0.501 | 0.745% | −0.0029 | 2.048 / 2.048 | 0.0383 |
| 3 | 0.99991 | 0.112 | 0.160 | 0.237% | −0.0070 | 0.652 / 0.652 | 0.0150 |

The selection rule minimizes pooled five-fold RMSE with a lower-degree tie break. The cubic repetition RMSE ranges from 0.130 to 0.194 K. Individual ten-row folds range from 0.063 to 0.259 K with SD 0.047 K. The linear fit underfits. The cubic shows a larger relative gap between training and validation errors but still improves absolute validation error over the quadratic. These results do not establish performance beyond this design. [Scores](../results/standard_pce/A/scores.csv) · [Repeats](../results/standard_pce/A/repeats.csv) · [Predictions](../results/standard_pce/A/oof.csv)

## Paired learning curves and response behavior

For each split fit on the first 20, 30 and 40 training IDs, always scoring the same ten withheld inputs. For a supplementary 45-row point, split those ten into two ordered halves. Add one half to the 40 and score the opposite half, then swap. Each scored observation remains excluded from its own fit and retains its original 40-row training core. This changes validation block size and training dependence. The main selection uses only the 40-row fits. A 50-row regression has no unused Stage A rows, so its training error is shown separately.

| Actual fitting rows | Degree 1 RMSE / r | Degree 2 RMSE / r | Degree 3 RMSE / r |
|---|---:|---:|---:|
| 20 | 2.158 / 5 | 0.633 / 2 | Ineligible |
| 30 | 2.058 / 7.5 | 0.550 / 3 | Ineligible |
| 40 | 1.962 / 10 | 0.501 / 4 | 0.160 / 2 |
| 45 | 1.918 / 11.25 | 0.470 / 4.5 | 0.147 / 2.25 |

Increasing degree had a larger effect than adding these few rows. The cubic has only two admissible validation sizes. The modest reduction from 40 to 45 does not establish a plateau. Compare against PI-PCE and jointly assess errors, conditioning, derivative behavior and control sensitivity before any extension decision. [Degree and learning curves](../results/standard_pce/A/accuracy.pdf)

A 31³ endpoint-inclusive grid gives cubic partial derivatives of 0.0332–0.0461 K/W, 0.9663–1.0236 K/K and −93.53 to −6.89 K per unit S. The unconstrained cubic has the expected signs at all 29,791 points. This is a grid check only. The quadratic reverses the cooling trend at 1,239 points near low power and high S, even though its average errors are small. These are analytical surrogate predictions, with no additional CFD labels. Only five training points lie inside the experimental development hull. CFD approximation errors are distinct from experimental discrepancies and cannot define a hardware safety margin.

[Coefficient magnitudes and residuals](../results/standard_pce/A/coefficients.pdf) · [All coefficients](../results/standard_pce/A/coefficients.csv) · [Response surfaces](../results/standard_pce/A/surfaces.pdf) · [Physical gradients](../results/standard_pce/A/derivatives.pdf) · [Fan sign comparison](../results/standard_pce/A/fan_sign.pdf) · [Derivative and QR checks](../results/standard_pce/A/checks.csv)
