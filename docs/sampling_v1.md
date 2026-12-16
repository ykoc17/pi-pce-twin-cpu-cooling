# Sequential M1 sampling for standard and physics-informed PCE

## Scope and input contract

The [physical validation gate](validation_v1.md) permits a **conditional research GO**. The design represents hypothetical steady temperatures at externally prescribed CPU power. It supports emulation, educational uncertainty studies and offline cooling demonstrations only. It confers no authority to operate hardware, schedule workloads or predict throttling. The present simulation request is limited to ten Stage A jobs. Completion of A and all subsequent runs require manual approval.

Use the existing [Stage I reference](../results/setpoint/reference.json) unchanged. This choice uses only development marginals and is consistent with the [control decision](workload.md). The all-window column is descriptive. All input rows are window means.

| Coordinate | All 19 observations | 15 development observations | M1 reference box |
|---|---:|---:|---:|
| Total power of 18 CPUs, W | 384.7353–1786.2258 | 384.7353–1786.2258 | 384.7353–1786.2258 |
| Tunnel inlet, °C | 25–45.05556 | 25–45.05556 | 25–45.05556 |
| Measured actuator fraction | 0.435091–0.902143 | 0.435091–0.902143 | 0.435091–0.902143 |

The machine-readable bounds retain full precision. P and inlet temperature are disturbances. Only S is a routine control. The [frozen model](../configs/cfd/validation_v1.json) calculates Q(S) within the valid development interval 0.434–0.916. Its measured time-sample bands are 0.434–0.492, 0.561–0.618, 0.662–0.722 and 0.865–0.916. Values in the gaps require interpolation. Use the narrower window-mean range for design.

**Joint support is sparse.** Cases 1 and 2 have inlets near 25 and 35 °C with respective window-mean S near 0.44–0.47 and 0.57–0.61. Cases 3 and 5 have inlets near 45 °C with S near 0.67–0.71 and 0.88–0.90. The reserved fourth case covers another band near 45 °C. See the [actual input combinations](../data/derived/setpoint/development.csv) and [case ranges](../results/setpoint/case_domains.csv). No Case 4 residual entered sampling. The convex hull of development means occupies 17.38% of the normalized box. Hull membership indicates geometric interpolation only. It does not imply a measured combination, physical attainability or freedom from throttling.

| Prefix | Inside development hull | Inside calibration hull | S within measured development bands |
|---|---:|---:|---:|
| A | 5/50 | 3/50 | 23/50 |
| B | 11/75 | 7/75 | 34/75 |
| C | 15/100 | 9/100 | 45/100 |
| D | 30/150 | 19/150 | 67/150 |

The [support table](../results/sampling_v1/support.csv) evaluates all three coordinates jointly for each hull. The [projection figure](../results/sampling_v1/support.pdf) illustrates why two-dimensional overlap alone is insufficient. Neither hull nor fan bands filter samples.

## Reference measure

For input i with limits aᵢ and bᵢ, define uᵢ = (xᵢ − aᵢ)/(bᵢ − aᵢ) and ξᵢ = 2uᵢ − 1. Use independent uniform uᵢ on [0,1] as the computational reference. Both PCE variants can therefore use the same orthonormal Legendre products

$$
\Psi_{\alpha}(\xi)=\prod_{i=1}^{3}\sqrt{2\alpha_i+1}\,L_{\alpha_i}(\xi_i).
$$

For constraints expressed in physical units, scale derivatives by ∂/∂xᵢ = 2/(bᵢ−aᵢ) ∂/∂ξᵢ. The design is stratified and optimized, so rows are not independent Monte Carlo draws. Empirical correlations (inlet and S have development correlation about 0.886) are consistent with experimental controls. The product reference does not estimate operational frequencies. Sobol indices and propagated moments will describe this reference. Conditional online uncertainty at a selected S is a separate question.

## Exact nested construction

The [generator](../src/thermal_twin/sampling_v1.py) uses training seed 140521. Each coordinate has 25 equal blocks. Split each block into 12 microintervals, for 300 in total. The desired prefix occupancies per block are 2, 3, 4 and 6. These divide 12, so every stratum boundary is also a microinterval boundary.

1. Enumerate ordered six-slot patterns inside one block. At each partial prefix reject collisions in every still-relevant 2-, 3-, 4- and 6-bin partition. This ensures that at each specified size the selected slots occupy every local stratum once.
2. Independently sample a valid pattern per block and coordinate. Randomize uniformly inside the chosen microintervals. Permute coordinates independently within each new increment (50, 25, 25, 50). No old point moves.
3. At each size N, try 2,500 single-coordinate swaps between new rows only. Accept a strict reduction in N² times centered discrepancy plus 0.004 divided by the squared minimum Euclidean distance in the unit cube. This input-only heuristic rewards broad coverage and penalizes close pairs. It gives no guarantee of a global optimum.
4. Verify that every coordinate occupies precisely N distinct equal-width bins at each prefix, including after physical scaling and CSV reload. Check duplicates across the complete train and independent test designs. Store the sequence once. The first N rows define the corresponding cumulative design.

A generic maximin augmentation can leave marginal holes. Independent LHS restarts discard reuse. Here, stratification is an invariant of the construction and spacing improves through restricted swaps. A scrambled Sobol sequence (seed 140522, first 150 of a 256-point draw) provides an alternative with effortless nesting. The requested sizes do not coincide with its power-of-two balance points. The comparison is between these particular realizations, with additional optimization effort spent on the nested LHS.

| Prefix | New | Centered discrepancy, nested / Sobol | Min distance, nested / Sobol | Occupied 5×5 cells PT / PS / TS | Interior |
|---|---:|---:|---:|---:|---:|
| [A](../results/sampling_v1/stage_A.pdf) | 50 | 0.000631 / 0.001124 | 0.181 / 0.148 | 25 / 25 / 24 | 25 |
| [B](../results/sampling_v1/stage_B.pdf) | 25 | 0.000338 / 0.000610 | 0.144 / 0.095 | 25 / 25 / 25 | 36 |
| [C](../results/sampling_v1/stage_C.pdf) | 25 | 0.000217 / 0.000343 | 0.131 / 0.095 | 25 / 25 / 25 | 48 |
| [D](../results/sampling_v1/stage_D.pdf) | 50 | 0.000124 / 0.000171 | 0.106 / 0.079 | 25 / 25 / 25 | 73 |

[Quality metrics](../results/sampling_v1/quality.csv) · [Method comparison](../results/sampling_v1/quality.pdf)

Interior means all coordinates lie in [0.1,0.9) on the unit scale. Each lower and upper tenth contains 5, 7–8, 10 and 15 points per axis respectively. The largest distance from any face to the closest coordinate decreases from 1.61% to 0.67% of its range. Exact corners are not forced. These samples cannot certify boundary extrema. All four nested prefixes have zero duplicate points. Favor the nested design on both spacing and discrepancy at these budgets.

## Independent testing and extension policy

The [test design](../data/synthetic/M1-v1-sequential/test.csv) uses an independent randomized LHS with SciPy random-CD optimization, seed 937241. No test points were exchanged with training points or used in the training loss. Only an input audit was performed. All 50 strata are occupied per coordinate, discrepancy is 0.000636, minimum distance 0.14744 and minimum cross-design distance 0.03110. No duplicates occur. The [freeze](../data/synthetic/M1-v1-sequential/freeze.json) pins both ordered input files, seeds via the configuration digest, package versions, reference, model and generator.

The [training design](../data/synthetic/M1-v1-sequential/train.csv) starts with A. Review training-only fitting stability, condition numbers, repeated internal cross-validation, learning curves, physical checks and constraint behavior for both methods. Evaluate candidate degrees and physics weights within training folds. Compare both methods on common rows and splits. Keep physics collocation separate from test coordinates. Treat the provisional 1 K synthetic peak RMSE scale as a review trigger alongside underprediction and decision sensitivity. Extend to the next prefix only if development evidence warrants more labels. Stop at 150 and review limitations if still inadequate. Do not select points from observed residuals or adopt an automatic stopping rule here.

Keep all test outputs unavailable until the final training database, degree, coefficients, transformations, constraints and both surrogate models are frozen. Require manual approval before test execution even then. One final synthetic evaluation is distinct from experimental accuracy. Any test-driven revision requires another independent synthetic test for confirmatory claims.

## Data contract and reproducibility

The [schema](../configs/experiments/synthetic_schema_v1.json) documents the units, fields and null rules for the enriched records. The [pilot table](../results/sampling_v1/pilot.csv) uses the immutable one-based sequence index and first eligible stage. For example, tr033 belongs to A even if a future batch requests 100. The pipeline uses a numeric cumulative request (50 here). The training and test files use disjoint ID prefixes. Test rows have no training stage. The input-only test file deliberately contains no response columns.

Retain the raw CFD cache in `runs/cfd/pipeline/train` and the registry under `runs/cfd/pipeline/datasets/M1-v1-sequential`. Keep the same ordered design, dataset ID, partition, mesh, frozen implementation and mapping. The pipeline signature and run hashes guard against changed inputs. For a future approved extension, request the additional IDs in the next prefix and keep the existing successes. Failed runs remain in the manifest and must be reviewed. Never replace a failed coordinate with another point for convenience. Portable CSV evidence does not include full solver logs or mesh files.

The [sampling configuration](../configs/experiments/sampling_v1.json) leaves the demonstration threshold null. The flag in successful rows is unknown until an external threshold is specified. A future limit may annotate an analysis copy without changing or filtering the training labels. Neither the 94 °C throttling screen nor a high synthetic response defines a safe limit. The inclusion criterion is successful, numerically valid CFD. Preserve all hot labels to maintain the rectangular reference measure.

From the repository root with the Linux environment and OpenCFD v2512 active, the following commands reproduce the analysis.

```bash
python -m thermal_twin.sampling_report design
python -m thermal_twin.sampling_v1 pilot
python -m thermal_twin.sampling_report pilot
python -m pytest -q tests/test_sampling_v1.py
```

The first command audits the design. The second can submit only the ten selected jobs, reusing cached successes. The third uses those local run records. The tests regenerate both input files in memory and compare exact bytes without submitting CFD. Initial creation used `python -m thermal_twin.sampling_v1 freeze` once. It refuses to overwrite a frozen sequence. A separate clean checkout with an empty design directory is needed for fresh creation. The [freeze manifest](../data/synthetic/M1-v1-sequential/freeze.json) records NumPy and SciPy versions because generator and optimization behavior can vary between releases.

## Pilot selection and checks

Select the nearest Stage A point to the unit-cube center and the one maximizing normalized P minus normalized S. Add the farthest point from the existing subset repeatedly, using nearest-neighbor distance, until ten unique points are selected. This deliberately covers contrasting loads and cooling conditions. It is not a probability sample for estimating exceedance rates.

The [report builder](../src/thermal_twin/sampling_report.py) verifies the job against the frozen model and sample, rechecks stationarity, residuals, pressure and outlet stability, interface exchange, regional and global balances, and compares extracted outputs to the original run summary. It checks Q(S), division by nine, velocity using the verified mesh opening, both integrated P/18 sources, and the maximum of the two CPU peaks. The [pilot figure](../results/sampling_v1/pilot.pdf) shows both absolute temperature and rise above the inlet.

### Findings

All **10/10** runs passed. The largest last-100 residual was 1.69 × 10⁻⁸. Absolute mass and energy imbalance fractions were below 2.78 × 10⁻¹¹ and 4.48 × 10⁻¹¹ respectively. The largest regional imbalance was below 4.19 × 10⁻⁹ W. The reported CPU temperatures were stationary at stored precision over the final 100 steps. These checks cover numerical consistency at these points. They do not extend the two-point mesh study or validate the hardware response.

| ID | P (W) | Inlet (°C) | S | CPU1 peak (°C) | CPU2 peak = modeled maximum (°C) | Δp (Pa) |
|---|---:|---:|---:|---:|---:|---:|
| tr001 | 1497 | 41.13 | 0.439 | 88.08 | 110.13 | 3.26 |
| tr003 | 440 | 27.73 | 0.823 | 39.44 | 42.81 | 7.65 |
| tr007 | 1623 | 26.55 | 0.462 | 76.64 | 99.28 | 3.48 |
| tr016 | 496 | 44.26 | 0.792 | 57.56 | 61.51 | 7.25 |
| tr020 | 882 | 25.28 | 0.510 | 51.71 | 62.78 | 3.98 |
| tr023 | 454 | 34.60 | 0.453 | 48.70 | 55.16 | 3.40 |
| tr033 | 1307 | 35.71 | 0.658 | 72.32 | 84.91 | 5.61 |
| tr034 | 1236 | 25.67 | 0.895 | 57.96 | 66.64 | 8.61 |
| tr038 | 1617 | 43.30 | 0.642 | 88.90 | 104.89 | 5.42 |
| tr042 | 1649 | 41.54 | 0.865 | 84.94 | 96.94 | 8.21 |

tr007 produced the largest rise above inlet (72.73 K). tr001 produced the highest absolute temperature because of the combination of high load, warm inlet and low cooling. tr038 and tr042 have similar high loads. The higher fan setting in tr042 coincides with about 6.19 K less rise despite slightly more power. Across the ten points, peak rise divided by per-CPU power decreases from 0.830 to 0.597 K/W in increasing S order. This diagnostic is consistent with the fixed-property model. Inputs co-vary, so these points cannot prove global monotonicity. None of the hot points was removed.

### Computational budget

[Timing](../results/sampling_v1/timing.json) · [Projected hours](../results/sampling_v1/budget.csv)

Ten fresh jobs on two local workers took 549.58 seconds elapsed, giving 54.96 elapsed seconds per completed point. Individual jobs took 94–149 s, averaging 109.74 s. Use two workers when the existing memory and CPU checks permit. Costs below scale measured batch throughput linearly, without assuming ideal speedup. They exclude retries, surrogate fitting and other workloads. Budget extra time for host contention.

| Prefix | Added training minutes from prior stage | Cumulative training minutes | Training minutes still needed after pilot | Total minutes including deferred 50 tests |
|---|---:|---:|---:|---:|
| A | 45.8 | 45.8 | 36.6 | 91.6 |
| B | 22.9 | 68.7 | 59.5 | 114.5 |
| C | 22.9 | 91.6 | 82.4 | 137.4 |
| D | 45.8 | 137.4 | 128.2 | 183.2 |

The final column includes already completed work. The separate test cost would be about 45.8 minutes when eligible. At this checkpoint exactly ten training labels and zero test labels have been generated. No extension decision has been made.
