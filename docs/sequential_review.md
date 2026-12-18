# Stage A joint surrogate review

**Decision update.** STOP approved. The [final freeze](surrogate_freeze.md) supersedes the pending recommendation below.

## Approved rules before the decision

The user explicitly approved the [criteria](../configs/experiments/sequential_review.json) before their application to STOP or EXTEND and before any further CFD. The provisional Stage A results already existed and informed the discussion. This is a training-only review, not a blind preregistration. Hold these limits fixed. Thermal-boundary assessment was expressly deferred. No demonstration temperature is assigned. Neither a CPU safety limit nor the experimental throttling screen enters the decision.

Each family must supply a candidate satisfying every requirement below. Score all pooled out-of-fold predictions in the original 20 repetitions of five folds. Errors are predictions minus M1, in K. Repeat SD is the sample standard deviation of the 20 complete repetition RMSEs. Check rank, ratio, conditioning and signs in **every main fold and the full refit**.

| Check | Approved threshold | Rationale |
|---|---|---|
| RMSE and MAE | ≤0.50 and ≤0.40 K | The earlier 1 K review scale is the illustrative engineering resolution. The half-kelvin RMS allowance reserves headroom and the smaller MAE limits routine errors. |
| Maximum absolute error and worst underprediction | Both ≤1 K | Limit observed errors to one resolution increment and separately track the direction most relevant to cooling. These gates overlap mathematically. |
| Repeat RMSE SD | ≤0.10 K | Allow one fifth of the RMSE budget for sensitivity to the partition. |
| Rank and ratio | Full column rank and at least two rows per coefficient | Enforce identifiability and the original conservative oversampling rule for both families. |
| Matrix condition | 2-norm condition ≤30 | Screening ceiling on relative sensitivity in the fixed orthonormal coordinates. Leaves a wide floating-point margin and catches unstable sampling geometry. |
| Sign behavior | Zero violations beyond 10⁻⁸ on the 31³ endpoint-inclusive grid | Preserve nondecreasing response to P and inlet, nonincreasing response to S. Tolerance applies to each signed physical slope in K/W, K/K or K/fraction. |

The calibrated coarse-to-medium peak shifts were 0.061 and 0.199 K at two development points. M1 experimental peak RMSE was 1.20 K at three screen-negative windows and 5.50 K over one whole case. These are different sources of error. The thresholds put typical emulation error below the physical discrepancy while avoiding a demand for precision far beyond mesh evidence. Neither grid comparisons nor training errors guarantee hardware accuracy. This budget supports research use. Quantiles, Sobol indices and constrained decisions still need separate checks.

Choose the lowest pooled RMSE among passing candidates, breaking ties by lower degree. Recommend STOP at the first planned stage with both families passing. A paired reduction must be at least 0.10 K and strictly greater than its across-repeat SD to count as practically meaningful. This is a descriptive effect-size screen. A plateau cannot rescue a failed criterion. Passing does not require extending the database to prove saturation. If either family fails, inspect approximation bias, conditioning, constraints and coverage before recommending a single next increment. At the maximum budget report unresolved failure. Require separate approval for every batch, the stopping decision and subsequent model freeze before any independent testing.

## Stage A assessment

**Recommend STOP at 50, pending manual approval.** Stage A is the smallest planned database and the first pass for both families. The maximum budget is optional. Stopping here would avoid 100 training solves relative to 150. It does not show that fewer than 50 would suffice or that no further improvement is possible.

The [assessment](../src/thermal_twin/sequential_review.py) replays both estimators with the published Stage A reference, exact paired split order and approved sample ratios. It checks predictions against the archived out-of-fold files, verifies final-fit coefficients against the provisional models and checks the fold ranks and conditioning. The [decision record](../results/sequential_review/A/recommendation.json) holds protocol and training hashes. Only Stage A has been executed. There was no final freeze, test access, additional simulation or physical model change.

| Family and degree | RMSE K | MAE K | Max absolute / under K | Repeat SD K | Worst condition | Sign-violating fits / 101 | Outcome |
|---|---:|---:|---:|---:|---:|---:|---|
| Linear, both | 1.962 | 1.477 | 6.741 / 6.741 | 0.094 | 1.35 | 0 | Fail accuracy |
| Standard quadratic | 0.5013 | 0.363 | 2.048 / 2.048 | 0.038 | 2.22 | 101 | Fail RMSE, extremes and signs |
| PI quadratic | 0.618 | 0.442 | 2.679 / 2.679 | 0.034 | 2.22 | 0 | Fail accuracy |
| Cubic, both | 0.1598 | 0.1119 | 0.652 / 0.652 | 0.0150 | 6.61 | 0 | Pass |

The full and fold matrices have ranks 4, 10 and 20. Ratios in the 40-row main folds are 10, 4 and 2, increasing to 12.5, 5 and 2.5 at full refit. The cubic full-fit condition is 2.46. Comparability requires at least twice as many rows as coefficients in every fold. At the planned 50, 75, 100 and 150 stages the largest eligible degrees by count alone would be 3, 3, 4 and 5. Degree six needs 168 fitting rows. Eligibility never forces promotion. Later ranks, errors and conditioning are unknown.

The standard cubic already meets the constraints, so both full fits agree and both have identical errors across the common main folds. Recommend the **standard cubic as prospective primary** because it needs no constrained optimizer or collocation during training. Retain the PI cubic as the matched comparator. This is a recommendation, not a predeclared final model. There is no demonstrated training-label saving for PI-PCE.

[Candidate ledger](../results/sequential_review/A/candidates.csv) · [Conditioning and accuracy by degree](../results/sequential_review/A/conditioning.pdf) · [Approval limits and violation locations](../results/sequential_review/A/checks.pdf)

## Learning and sample efficiency

| Actual fitting rows | Linear, both | Standard quadratic | PI quadratic | Cubic, both | Best eligible degree by CV error |
|---|---:|---:|---:|---:|---:|
| 20 | 2.158 | 0.633 | 0.766 | — | 2 |
| 30 | 2.058 | 0.550 | 0.683 | — | 2 |
| 40 | 1.962 | 0.501 | 0.618 | 0.160 | 3 |
| 45 | 1.918 | 0.470 | 0.592 | 0.147 | 3 |

Entries are pooled RMSE in K. The best curve selects by prediction error among regression-admissible candidates. Winning this descriptive comparison does not imply passing the physical or error gates. It reuses selection data and is not an independent performance estimate. The 20 and 30 fits use ordered subsets of each 40-row pool and exactly the same ten validation observations. At 45, add the opposite half of the withheld block and predict each half in turn. Thus each repeat scores the same 50 IDs once per method and fit size. There is no unused training point for scoring the full 50-row fit. The 20 repetitions share data, so variability describes partition sensitivity rather than independent replication.

For each paired step subtract the larger-fit RMSE from the smaller-fit RMSE within each repetition before computing its mean and SD. These gains can differ from differences of pooled RMSEs. Moving from 30 to 40 gives best-curve gains of 0.387 K (SD 0.069) and 0.521 K (SD 0.068) for standard and PI respectively. Both clear the rule. The cubic becomes admissible at 40. The standard fixed quadratic gains only 0.046 K on this step. At the same 40-row size the cubic cuts standard quadratic RMSE by 0.341 K. These results implicate insufficient expressiveness of the lower degrees. No fixed-degree step clears both improvement requirements. The cubic 40-to-45 paired gain is 0.01231 K with SD 0.01233 K. This supports stopping together with the absolute pass. Two cubic sizes cannot establish asymptotic saturation.

[Curves](../results/sequential_review/A/learning.pdf) · [Fixed-degree data](../results/sequential_review/A/learning.csv) · [Best eligible data](../results/sequential_review/A/best.csv) · [Paired improvements](../results/sequential_review/A/improvements.csv)

## Physical consistency and difficult regions

The full standard quadratic has 1,239 wrong fan signs out of 29,791 nodes (4.159%). These occur at 384.74–758.47 W and S = 0.7932–0.9021 across the inlet range. The worst reversal is +10.853 K per unit S. The other full fits have zero violations. The PI quadratic's affine derivative bounds hold globally to solver tolerance. The cubic signs are sampled only. The main fold sign totals in the ledger include the full refit and count repeated grid checks, not unique coordinates.

The diagnostic subsets use the highest fifth of reference power, highest fifth of inlet, and lowest fifth of S. Each includes ten distinct rows repeated 20 times and subsets can overlap. They do not enter the decision as additional thresholds.

| Cubic, both families | RMSE K | Maximum underprediction K |
|---|---:|---:|
| High power | 0.187 | 0.486 |
| High inlet | 0.260 | 0.652 |
| Low cooling | 0.253 | 0.652 |

[Region scores](../results/sequential_review/A/regions.csv) · [Full-model sign counts](../results/sequential_review/A/signs.csv) · [Violation coordinates and magnitudes](../results/sequential_review/A/locations.csv)

The training box extends beyond experimental joint coverage. No assessment of threshold crossings, safety margin or actual throttling was performed. Independent synthetic validation and the planned paired moment-preservation comparison remain deferred.

## Cost, reproducibility and approval state

The [measured Stage A CFD cost](production_v1.md) was 2,776.55 seconds (46.28 minutes) for 50 rows shared by both methods. No cost curve is extrapolated from unexecuted stages. The [cost and runtime figure](../results/sequential_review/A/cost.pdf) shows the one measured stage. The CPU replay of 1,303 fits with scoring took 0.259 s standard and 4.209 s PI including its grid checks. This single local wall-time observation excludes file I/O, plotting and separate full-model sign audits. Prediction speed-up belongs to the later validation step.

From the Linux project root run the following to replay training analysis. Timings vary with machine load. The scripts have no execution or freeze path.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m thermal_twin.sequential_review
python -m thermal_twin.review_plots
python -m pytest -q tests/test_sequential_review.py tests/test_pi_pce.py tests/test_standard_pce.py
```

Await manual STOP or EXTEND. A STOP approval permits preparing the final freeze. Request separate approval of that freeze before running any of the 50 independent synthetic test inputs. An EXTEND approval applies only to the 25 new Stage B training IDs.
