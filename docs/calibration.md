# Deterministic M1 calibration

## Scope and parameter selection

M1 remains the [selected structure](decisions.md). Use one constant effective fin coefficient H shared by both sinks. H is the additional conductance per envelope volume, in W/(m³ K). The [governing model](M1.md) transfers H times zone volume times the difference between mean sink-base and mean zone air temperature. Only incremental fin area enters H. Reducing H increases CPU temperatures at fixed power. The bulk outlet is constrained by energy conservation. H cannot change pressure in the frozen-property equations.

Start at 15,000 W/(m³ K), or 5.349 W/K per modeled envelope. The deterministic search spans 5,000–15,000 W/(m³ K), or 1.783–5.349 W/K per envelope. These are engineering scenarios within the earlier M1 screening envelope of 3,000–40,000. For scale, holding an illustrative effective area density of 500 m²/m³ fixed corresponds to film coefficients of 10–30 W/(m² K). Neither factor is measured. The nominal model already underpredicted both position means in the preceding matched comparisons, and increasing H further reduced temperature. The lower node allows a threefold reduction in conductance. Treat a boundary solution as unresolved. No fitted value is a measured hardware property.

[Parameter screening](../results/calibration/screening.csv) uses the matched 1,045 W coarse runs from the fin, power-sharing and additional-physics studies. The signed temperature changes below are in K. The perturbations have different sizes and serve as local engineering checks.

| Change | CPU1 | CPU2 | Decision |
|---|---:|---:|---|
| H halved | +9.28 | +9.80 | Large coherent effect, shared one-parameter fit |
| H increased 50% | −3.21 | −3.33 | Confirms direction and nonlinearity |
| Viscous drag increased 50% | +0.08 | +0.51 | Retain 10⁶ m⁻² |
| Inertial drag doubled | +0.02 | +0.19 | Retain 5 m⁻¹ |
| Passage airflow reduced 15% | +1.02 | +2.65 | Retain equal allocation. No independent passage flow measurement |
| Add 5 × 10⁻⁵ m² K/W contact resistance | +0.38 | +0.38 | Retain ideal contact. Similar thermal direction to lower H |
| Raise CPU1 share by 0.962 percentage points | +0.31 | −0.17 | Retain 50%. The [split study](power_split.md) found little peak benefit |

Do not infer drag from a [rack pressure label](physical_variants.md) with unresolved tap scope and inconsistent units. Retain zero additional heat in M1. The electrical residual does not identify a released heat fraction. Unknown contact, omitted heat, airflow redistribution, chip geometry and sensor bias can all affect the fitted H. The fit is conditional on these assumptions.

## Observations and objective

Read the frozen development release and the [screen](workload.md) through the power study's checked loader. Preserve all original identifiers, case and operating-period membership and inclusive windows. This work does not regenerate the 19-window release. It reads only the 15 development rows and their development-only socket and fan records. Ten windows have no apparent throttling, covering cases 1, 2, 3 and 5 with 3, 3, 3 and 1 observations respectively. Exclude three strong and two suspected windows without using their targets to fit parameters. A stricter sensitivity fit drops ss_0002 and ss_0011 because of intermittent 94 °C samples. The screen does not certify safe operation. No demand or electrothermal feedback model is introduced.

Compare each representative solid peak to the arithmetic average of the nine corresponding on-die window means. Assignment of CPU1 to upstream remains provisional. Use signed errors e in kelvin (prediction minus observation), numerically identical to Celsius differences. With C development cases and n_c windows in each, minimize

$$
J(H)=\frac{1}{C}\sum_c\frac{1}{n_c}\sum_{i\in c}\frac{e_{i1}^2+e_{i2}^2}{2}.
$$

The residual vector uses weights 1/√(2 C n_c) on each error. The common unit scale is 1 K. Both positions have the same kind of observation with no established difference in precision. Equal case influence avoids letting longer cases dominate. Time samples and sensors within a case are not independent replicates. The objective is a deterministic loss, without a noise likelihood. Equivalently, each window contributes squared error in the two-position mean plus one quarter of squared gap error. No separate penalty is added for the gap or rack maximum. The latter is the maximum of 18 sensor means, a different observable used only for diagnosis. Exclude outlet temperature because the mixed-mean value mostly tests total heat and flow and its measurement plane is uncertain. Pressure has neither a comparable tap pair nor H sensitivity. No normalization by absolute temperature is used.

## Numerical procedure

1. Retain M1 SST flow, upwind schemes, geometry, material properties, initialization and all solver gates. The 1,200-step coarse flow and 160-step frozen energy passes match the physical study. M1's [two-grid screen](M1.md) supports a coarse search, with direct medium checks at the solution using 1,800 flow iterations. No scheme or tolerance is adjusted against measured temperatures.
2. Run direct CFD at 5,000, 6,500 and 15,000 W/(m³ K) at each screened input using the serialized development Q(S). Increasing H must lower both peaks. Interpolate each peak separately by a quadratic in 1/H. The resistance-like coordinate follows the leading temperature drop at fixed heat rate. Interpolation is bounded to the CFD bracket.
3. Minimize the weighted residual vector using bounded trust-region reflective least squares. Start at the nominal value, scale H by 15,000, use relative step and cost tolerances of 10⁻¹², gradient tolerance 10⁻¹⁰ and at most 100 evaluations. Save every call including numerical derivative evaluations. Inspect the whole 401-point profile and check monotonicity of the forward responses. Round H to the nearest 10 for the independent CFD verification. The digits are for rerunning the solver, not a precision claim.
4. Evaluate the selected value directly at all ten points. Require maximum interpolation discrepancy below 0.1 K, one tenth of the previous 1 K grid budget. Adding the direct check as a fourth response node should shift the fitted H by no more than one 10-unit step. Use direct CFD for the reported full-data fit errors.
5. The common pipeline hashes solver inputs and code, reuses only completed compatible flow solutions and stores failed attempts. A missing or rejected node stops fitting. The driver records failures separately and can resume incomplete grids. Inspect unsuccessful records and solver logs before retrying. Never drop a failed point from the objective. If any inputs or equations change, use a new results directory.

## Grouped development assessment

Omit complete cases. Repeat the airflow family comparison and original-scale estimation inside each training partition using only its rows from the 999-row development fan table. The choice changes to linear when case 1 is omitted. Refit H for each fold using only the other three cases. No measurement from an omitted case estimates either mapping or H. The omission of cases 1 and 5 puts their S outside the corresponding training range. These are explicitly flagged extrapolation diagnostics only. The deployment mapping retains its bounds.

For computational economy the fold calculations interpolate the deterministic CFD response in flow as well as H. The tabulation uses all ten design locations generated at the original mapped flows, with only simulated outputs in the table. At each H, linearly interpolate (T_peak − T_inlet)/(P/18) in reciprocal tunnel flow, then restore each target input's power and inlet temperature. This relies on M1's fixed properties and near-linear thermal response. Small kinetic terms and movement of the hottest cell can break exact scaling. Flow outside the CFD knots uses the nearest end segment and is flagged separately. This is an approximate case-deletion exercise using a shared numerical table, not a fully independent set of per-fold CFD simulations. [Interior knot checks](../results/calibration/flow_interpolation_check.csv) quantify interpolation within the table only. All other physical parameters remain fixed. Case 4 is untouched.

## Reproduction

From the repository root with the Linux project environment and OpenFOAM v2512 active, retain the previous M1, power split, physical study and development mapping artifacts and run

```bash
python -m thermal_twin.calibration_runs
python -m thermal_twin.calibration_verify
python -m pytest -q tests/test_calibration.py
```

The first command prepares the three response nodes with two workers. The second runs the optimizer, direct checks and alternative contact experiment, then builds the report. To rebuild the analysis from accepted records without launching OpenFOAM use `python -m thermal_twin.calibration_report`. Retain the [study specification](../configs/cfd/calibration.json), [direct records](../results/calibration/runs), [simulation ledger](../results/calibration/simulations.csv), [optimizer trace](../results/calibration/history.csv) and [fold traces](../results/calibration/grouped_history.csv) together. The [candidate](../results/calibration/candidate.json) supplies an explicit physical override. The nominal M1 configuration remains unchanged.

## Grouped development checks

The [four refits](../results/calibration/grouped_fits.json) span 6,038–6,647 W/(m³ K). This spread measures dependence on the included cases. It is not a confidence interval. The largest interior airflow reconstruction error was 0.0081 K. Four of ten [omitted windows](../results/calibration/grouped.csv) fall outside their fold's training setpoint range (cases 1 and 5). Two also fall outside the numerical flow table (ss_0002 and ss_0019). Treat those as extrapolation diagnostics only.

With the refitted fan mapping, case-balanced position RMSE falls from 12.69 to 3.33 K. The corresponding rack maximum diagnostic falls from 14.59 to 3.78 K. The most serious missed peak is 8.61 K low at ss_0002 in the extrapolated case 1 fold. The case-balanced CPU2 minus CPU1 gap RMSE increases from 2.33 to 2.90 K. The shared H changes the overall thermal level more readily than the position difference. The remaining discrepancy matters for cooling control. These errors provide no certified safety margin.

## Direct results

The optimizer terminated on relative cost change after eight function evaluations, with no active bound. The [profile](../results/calibration/objective.pdf) has one interior minimum at 6,283 W/(m³ K). Use **6,280 W/(m³ K)** for review. Each envelope then contributes about 2.24 W/K. Repeating the ten windows with direct OpenFOAM solves gives the following [case-balanced RMSEs](../results/calibration/metrics.csv) in K.

| Observable | Nominal | Fitted |
|---|---:|---:|
| Both positions, calibration objective square root | 12.76 | 2.78 |
| CPU1 | 13.56 | 3.00 |
| CPU2 | 11.90 | 2.55 |
| Rack maximum diagnostic | 14.69 | 3.27 |
| CPU2 minus CPU1 gap | 2.25 | 2.85 |

The [position residuals](../results/calibration/residuals.pdf) have pooled means of −1.62 K for CPU1 and +1.20 K for CPU2. The small combined bias of −0.21 K masks opposing errors. Every fitted gap exceeds its observed counterpart. The [window table](../results/calibration/direct.csv) preserves the times and signed errors. Compare the [grouped results](../results/calibration/grouped.pdf) before interpreting the fit as transferable.

The grouped position RMSE is 1.97 K within the fold setpoint range and 4.27 K outside. These subsets involve different cases and loads. Their difference cannot be attributed solely to extrapolation.

## Verification, identifiability and cost

The [direct objective](../results/calibration/summary.json) decreased from 162.748 to 7.741 K², a 95.24% reduction. The largest direct interpolation error was 0.0041 K. The four-node refit gave 6,282.5 W/(m³ K), within one unit of the continuous three-node optimum. Removing the two intermittent windows gave 6,325 W/(m³ K), a 0.7% shift. Near the optimum, a 100 W/(m³ K) step changes the weighted prediction vector by about 0.32 K in norm.

The [normalized sensitivity columns](../results/calibration/confounding.json) for H and contact resistance have cosine −0.99916 and condition number 48.7. This uses a local H derivative and the earlier finite contact change at nominal H. A [direct M6 check](../results/calibration/alternative_contact.json) at ss_0012 with H = 6,392 W/(m³ K) and contact resistance 5 × 10⁻⁵ m² K/W changes CPU1 by +0.028 K and CPU2 by −0.002 K relative to calibrated M1. This demonstrates a local ambiguity. It does not establish equivalence throughout the domain. Retain ideal contact and interpret H conditionally.

The [medium-grid repeats](../results/calibration/mesh.csv) increased modeled maxima by 0.061 K at ss_0008 and 0.199 K at ss_0012. Across both CPU positions the largest change was 0.285 K and the largest relative change was 0.974% of medium-grid rise. Both checks pass, narrowly for relative rise. Two repeats cannot establish grid independence everywhere. Across 44 M1 records the largest absolute energy and mass imbalance fractions were 3.21 × 10⁻⁹ and 1.60 × 10⁻⁹ or smaller, and the largest recorded last-100 residual was below 3.50 × 10⁻⁸.

The 44 M1 records comprise 30 coarse nodes, ten coarse fitted checks and four medium comparisons. Five nominal records came from earlier studies. The other 39 attempts and the M6 diagnostic sum to about 2,174 seconds (36.2 worker-minutes) including preparation. Concurrent attempts overlap. Counting the 12 distinct flow solves once and all 45 energy solves gives about 3,837 solver-seconds including archived work. The two-worker fitted M1 check batch took 298 seconds elapsed with flow reuse. No production runs or independent experimental validation were performed.
