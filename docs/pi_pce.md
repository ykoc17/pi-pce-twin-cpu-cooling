# Stage A physics-informed polynomial chaos

**Provisional choice.** Keep the cubic as the PI-PCE comparison model. Its ordinary least-squares solution already satisfies the sampled constraints, so the two cubic coefficient vectors coincide. Monotonicity enforcement repairs the quadratic's fan reversal at the cost of increased error. Stage A shows no accuracy or sample-efficiency advantage from these constraints. Neither model nor the final training count is frozen.

## Scope of the physical assumptions

The [released training data](production_v1.md) represent a fixed-property M1 passage with externally prescribed total CPU power, inlet temperature and actuator fraction. More CPU heat at fixed cooling is expected to increase temperatures. A warmer inlet raises the thermal reference. Increasing S increases mapped flow and is expected to cool the solids. These are weak sign constraints. They impose neither an exact unit inlet slope nor a particular amount of cooling. They do not model changing processor power, workload, throttling or recovery.

[Compatibility audit](../results/pi_pce/A/compatibility.json) · [Earlier local perturbations](../results/verification/perturbations.csv)

- Of 1,225 unordered Stage A pairs, 305 can be ordered in all three coordinates after replacing S by −S. For each such pair the peak must be at least as high for higher P, higher inlet and lower S. All 305 satisfy this necessary condition. The smallest observed increase is 7.168 K. No pair isolates just one input. The other 920 pairs cannot test this ordering.
- Peak rise divided by P/18 decreases across all 49 consecutive differences in increasing S order. This corroborates the expected cooling trend under the approximate linear heat response. It cannot isolate partial derivatives.
- At ss_0008 and ss_0012 the earlier M0 one-at-a-time tests found slopes of +0.272 and +0.244 K/W, approximately +1 K/K at both inlets and −150 and −321 K per fractional setpoint unit. M0 lacks the active M1 fins. Only the directions are supporting evidence. No M0 labels enter the fit.
- The signs were specified in advance. The whole-release check is a compatibility audit that stops on contradictory orderings. It estimates no parameters or constraints from validation labels. Constraint coordinates and signs are independent of labels. No additional CFD or reserved targets were used.

## Constrained regression

Use the [standard model's](standard_pce.md) input order, independent uniform reference bounds, total-degree indices and orthonormal Legendre functions. Let $s=(1,1,-1)$, $\xi_i=2(x_i-a_i)/(b_i-a_i)-1$ and $\phi_k(t)=\sqrt{2k+1}L_k(t)$. At collocation point $x^{(j)}$ the signed derivative row for coordinate i is

$$
G_{(i,j),\alpha}=s_i\frac{2}{b_i-a_i}\phi'_{\alpha_i}(\xi_i^{(j)})
\prod_{k\ne i}\phi_{\alpha_k}(\xi_k^{(j)}).
$$

The [constraint implementation](../src/thermal_twin/pi_pce.py) differentiates the Legendre polynomial coefficients analytically. Multiplication by $2/(b_i-a_i)$ converts to K/W, K/K and K per unit fraction respectively. With $A_{j\alpha}=\Psi_\alpha(x^{(j)})$ on the training points and $y$ the CFD peak vector, solve

$$
\min_c\ \tfrac12\Vert Ac-y\Vert_2^2 \quad\text{subject to}\quad Gc\ge0.
$$

Collocation adds inequalities without adding temperature observations. Every fit first passes the same oversampling and rank checks as ordinary regression. Full column rank gives a strictly convex quadratic objective. A constant temperature is feasible. A feasible ordinary minimizer already solves the constrained problem.

Let $c_0$ be the SVD least-squares solution. Since $A^T(Ac_0-y)=0$, the increase in squared error is $\Vert A(c-c_0)\Vert^2$. With thin QR factorization $A=QR$ and $z=R(c-c_0)$ the correction solves

$$
\min_z\ \tfrac12 z^Tz\quad\text{subject to}\quad Bz\ge-Gc_0,\qquad BR=G.
$$

Use triangular solves for B and the back transformation, with no explicit inverse or normal equations. Scale each inequality and its right side by the same positive row norm. SciPy SLSQP uses the exact gradient z, tolerance 10⁻¹² and at most 500 iterations. After solving, check success, finite coefficients, primal feasibility in physical coordinates and the infinity norm of stationarity $z-B^T\lambda$ using the scaled rows and multipliers (limit 10⁻⁶). No regularization or penalty weight enters. The numerical sign tolerance is 10⁻⁸ in the corresponding derivative units.

## Enforcement and verification

For total degree at most two, each signed partial derivative is affine or constant. Every interior value is a convex combination of the eight vertex values. The 24 corner inequalities therefore certify all three signs on the box to numerical tolerance. This certificate concerns the polynomial alone.

For higher degrees use a 5³ tensor grid including eight corners, edges, faces and 27 strictly interior points. The resulting 375 inequalities are followed by a 31³ endpoint-inclusive diagnostic grid (29,791 points). For each sign with a violation, append its worst diagnostic row and solve again. Allow up to 30 refinement rounds. The run fails on unresolved violations or unsuccessful optimization. Dense sampling can miss narrow violations between points. No global certificate is claimed for the cubic. The grid is a constraint diagnostic, never a new CFD validation set.

All Stage A cubics passed without added rows. An [automated counterexample](../tests/test_pi_pce.py) uses a unit-box cubic with fan derivative $0.006-(S-0.375)^2$. This is negative at all five initial S levels yet positive near 0.375. The test verifies rejection with refinement disabled and correction on the diagnostic grid when enabled.

## Same training evidence and complexity

The [study](../src/thermal_twin/pi_study.py) reuses the [shared split plan](../results/pce_splits/A.json), standard design matrices and metric functions. It verifies release and split hashes, identical eligibility, ranks and condition numbers, and pairs predictions by degree, repetition, fold, fitting size and observation ID. It uses no test data. The [standard configuration](../configs/experiments/standard_pce.json) controls the sample-dependent search. At 50 rows, degrees 1, 2 and 3 have 4, 10 and 20 coefficients. Degree 4 needs 70 fitting rows at the minimum ratio of two. Physics never relaxes this rule.

| Degree | Full / CV ratio | Full rank | Full / worst CV condition | Full RMSE standard / PI (K) |
|---|---:|---:|---:|---:|
| 1 | 12.5 / 10 | 4 | 1.01 / 1.35 | 1.694 / 1.694 |
| 2 | 5 / 4 | 10 | 1.26 / 2.22 | 0.315 / 0.455 |
| 3 | 2.5 / 2 | 20 | 2.46 / 6.61 | 0.058 / 0.058 |

Across 1,303 admissible fits including full fits, subsets and paired half-folds, 804 ordinary optima were feasible immediately. All 499 required corrections converged in at most two SLSQP iterations each. The largest stationarity residual was below 6 × 10⁻¹⁵. The worst signed constraint margin was −3.38 × 10⁻¹⁴ from roundoff. No constrained fit violated tolerance. All designs had full rank. The highest condition number including smaller subsets was 8.29.

[All fit diagnostics and singular values](../results/pi_pce/A/fits.csv) · [Summary](../results/pi_pce/A/diagnostics.csv) · [Full fits](../results/pi_pce/A/full.csv)

## Paired validation

Use 20 repetitions of five folds with 40 fitting rows and ten validation rows. Pool predictions with equal weight. Signed error is prediction minus CFD. nRMSE uses the 67.32 K observed training range. Underprediction is the largest positive shortfall. The following are training-only model selection statistics.

| Model | R² | MAE K | RMSE K | nRMSE | Bias K | Max absolute / under K | Repeat RMSE SD K |
|---|---:|---:|---:|---:|---:|---:|---:|
| Linear, both | 0.98673 | 1.477 | 1.962 | 2.915% | −0.0284 | 6.741 / 6.741 | 0.094 |
| Quadratic standard | 0.99913 | 0.363 | 0.501 | 0.745% | −0.0029 | 2.048 / 2.048 | 0.038 |
| Quadratic PI | 0.99868 | 0.442 | 0.618 | 0.918% | −0.0251 | 2.679 / 2.679 | 0.034 |
| Cubic, both | 0.99991 | 0.112 | 0.160 | 0.237% | −0.0070 | 0.652 / 0.652 | 0.015 |

All 100 ordinary quadratic five-fold fits exhibited sign violations. The full quadratic had 1,239 wrong fan signs on the grid, with maximum positive fan slope +10.85 K per unit S. Enforcing the vertex conditions removed these reversals globally. Its coefficient change has Euclidean norm 0.329 K. The pure second-order fan coefficient fell from 0.719 to 0.429 K and the power–fan interaction changed from −1.488 to −1.358 K. This reduces flexibility at high S and low power. The cubic already satisfied all sampled signs, so its constrained and ordinary response surfaces coincide. The plots emphasize the quadratic where differences exist.

[Accuracy](../results/pi_pce/A/accuracy.pdf) · [Response surfaces](../results/pi_pce/A/surfaces.pdf) · [Fan slopes](../results/pi_pce/A/sign.pdf) · [Coefficient and temperature changes](../results/pi_pce/A/change.pdf) · [Coefficient table](../results/pi_pce/A/coefficients.csv)

## Sample efficiency and provisional selection

| Fitting rows | Linear, both | Quadratic standard / PI | Cubic, both |
|---|---:|---:|---:|
| 20 | 2.158 | 0.633 / 0.766 | Ineligible |
| 30 | 2.058 | 0.550 / 0.683 | Ineligible |
| 40 | 1.962 | 0.501 / 0.618 | 0.160 |
| 45 | 1.918 | 0.470 / 0.592 | 0.147 |

Entries are pooled RMSE in K. The 20-, 30- and 40-row fits use nested training pools and identical validation rows. The supplementary 45-row fits add half the validation block to the fitting pool and predict the opposite half, then swap. The 50-row fit has no unused Stage A rows. No lower-ratio experiment was used. Quadratic PI at 40 rows roughly matches standard quadratic at 20 rows, which argues against a sample saving. Neither method improves the cubic at equal sizes. Two cubic learning points are insufficient to establish saturation.

First require adequate design rank, fit ratio, numerical convergence and sign feasibility. Among admissible PI models minimize paired five-fold RMSE with a lower-degree tie break. Review worst underprediction and the strength of the sign evidence separately. The cubic wins on RMSE and worst shortfall, with sampled consistency. Retain the certified quadratic as an alternative if global shape certification becomes mandatory. No operational safety follows. The joint review must decide training size and final models later. Keep independent synthetic testing and moment preservation assessment deferred until then.

[Learning curves](../results/pi_pce/A/learning.pdf) · [Paired scores](../results/pi_pce/A/comparison.csv) · [Repeat scores](../results/pi_pce/A/repeats.csv) · [Out-of-fold predictions](../results/pi_pce/A/oof.csv)

## Reproduction and reuse

From the repository root in the pinned Linux environment, use the same published training stage and matching [standard baseline](standard_pce.md). Replace A only when a later prefix and its standard comparison have been published. The [PI configuration](../configs/experiments/pi_pce.json) controls diagnostics and refinement.

```bash
python -m thermal_twin.pi_study A
python -m thermal_twin.pi_report A
python -m pytest -q tests/test_pi_pce.py tests/test_standard_pce.py tests/test_production.py
```

The [provisional model](../results/pi_pce/A/provisional.json) uses the common Legendre format. Its metadata records physical signs, solver path, grid, tolerance, training and split identifiers, eligibility and fit diagnostics. The model object provides the same prediction, gradient and moment methods as standard PCE.

```python
from thermal_twin.standard_pce import StandardPCE
from thermal_twin.pi_pce import fit

model = StandardPCE.load("results/pi_pce/A/provisional.json")
peak = model.predict([[1200., 35., 0.70]])
slopes = model.gradient([[1200., 35., 0.70]])
# For a future approved training array X and target vector y
# candidate, diagnostics = fit(X, y, model.bounds, degree=3)
```
