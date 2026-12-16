# M1 experimental validation gate v1

## Freeze and scope

The [versioned snapshot](../configs/cfd/validation_v1.json) and [SHA-256 digest](../configs/cfd/validation_v1.sha256) were created before loading validation targets for this study. The [frozen driver and scoring functions](../src/thermal_twin/validation_v1.py) use the previously published [input-only table](../results/setpoint/coverage.csv) for the primary simulations. The snapshot pins CAD and mesh hashes, mesh specification, solver build, solver and material settings, implementation hashes, the full fan mapping, [calibration](calibration.md), observation definitions, case membership, screening rules and intended-use decision criteria. The driver creates the freeze exclusively and rejects changes. As with other repository checksums, this is a reproducibility record, not a third-party timestamp.

The [prospective split](validation.md) reserved **one experimental case**, Case 4. The 15 development windows in cases 1, 2, 3 and 5 supplied the mapping and development evidence. Calibration used ten screened development windows. The four reserved windows are correlated observations, not four independent validation experiments. Historical release preparation and screening had already seen the measurements. The new comparison is independent of fitting under this split. It cannot provide an untouched validation set for a future revision informed by these results.

## What was predicted

Use measured window means of total CPU power P in W, inlet temperature in °C and actuator fraction S. Evaluate the serialized development power law at mean S, then divide the tunnel flow by nine. Each CPU gets P/18. The primary model has no measured airflow input, measured split, auxiliary heat, bypass, contact resistance or observed temperatures. Both sinks use H = 6,280 W/(m³ K), viscous resistance 10⁶ m⁻² and inertial resistance 5 m⁻¹. Use the same one-cell-deep coarse mesh, constant properties, SST flow and coupled thermal solution as calibration. OpenCFD v2512 runs 1,200 flow and 160 energy steps. The initial solution, schemes, boundary conditions and conservation checks are those of [M1](M1.md).

For both paths compare the larger solid peak with the largest of the 18 on-die window means. A time average of instantaneous maxima would be a different target. CPU1 and CPU2 diagnostics compare each solid peak with nine sensor means at that position, averaged across servers. Upstream assignment remains an assumption. Outlet diagnostics compare a mass-flux-weighted passage exit temperature with the window average of the reported server mean outlet channel. Locations, mixing and non-CPU heat differ. The primary and measured-flow tables retain both modeled static drop and the source WT3_SA3 pressure channel. **No pressure error** is computed because of the [tap and unit ambiguity](physical_variants.md).

The diagnostic substitutes measured tunnel flow for Q(S) with all other model choices fixed. For peak temperature, signed end-to-end error equals

$$
[\hat T(Q(S))-\hat T(Q_{meas})]+[\hat T(Q_{meas})-T_{obs}].
$$

The first term isolates the prediction change from flow substitution within M1. The second includes model discrepancy, rack variability, sensor and input uncertainty, and numerical error. Neither establishes the actual passage flow.

## Eligibility and scoring

Keep all four inclusive windows and the original identifiers. Check measurements against the raw five-minute records. Reapply the unchanged [screen](../configs/experiments/workload.json) and verify agreement with the existing labels. The normal subset means no apparent throttling. Strong and suspected form a separate stratum. Indeterminate windows remain distinct. All contribute to prescribed-power thermal validation. Power is externally supplied even when affected by throttling. No workload, throttling onset, power feedback or recovery is predicted. The 94 °C screen is not a safety limit.

Errors are predictions minus measurements. For n equally weighted windows report mean signed error, mean absolute error, root mean square error, maximum absolute error and largest underprediction max(0, −min error). Temperature differences are in K and flows in m³/h. Range-normalized RMSE is 100 × RMSE divided by the observed maximum minus minimum of the same quantity in that subset. It is undefined at zero range and unstable for small spans. Descriptive R² is 1 − SSE/SST only for four or more nonconstant observations. With one independent case it cannot establish predictive skill across cases. Blank metrics indicate undefined or empty groups. No noise model, confidence interval or safety bound is inferred.

The predeclared educational gate requires all four accepted primary solves and increasing modeled peak along the observed load sequence. The latter is a joint trajectory check because S also varies. Extrapolation or insufficient independent cases restricts any approval to conditional use. There is no approved engineering tolerance for rack errors. No safety-critical authorization is possible.

## Reproduction

Use the repository root, Linux project environment and OpenFOAM v2512. The original freeze was created once with `python -m thermal_twin.validation_v1 freeze`. Do not regenerate it. Verify the digest before replay.

```bash
python -c 'from thermal_twin.validation_v1 import check; check()'
python -m thermal_twin.validation_v1 primary
python -m thermal_twin.validation_flow
python -m thermal_twin.validation_report
python -m pytest -q tests/test_validation_v1.py
```

The two study directories under `runs/cfd/validation_v1/` isolate primary and measured-flow jobs. Both use the pipeline's diagnostic namespace to exclude training and synthetic test databases. Reuse the original cache for exact replay. To audit the saved records without running the solver, omit both simulation commands. A clean rerun with new job identifiers must use a separate checkout with a fresh results directory. A missing or rejected run blocks scoring. Preserve failure files for review. The [manifest](../results/validation_v1/manifest.json) links recorded runs, data releases and tables by digest.

## Implications for a future surrogate

Three error sources must remain separate.

1. **Discretization.** At the fitted H, the [existing two-grid development check](../results/calibration/mesh.csv) moved the modeled maximum by +0.061 and +0.199 K on refinement at two operating points. The largest individual position change was 0.285 K, or up to 0.974% of temperature rise across checks. These are sensitivity estimates, not a GCI, an uncertainty interval or a bound on Case 4. The nonlinear convergence and conservation gates address different numerical errors.
2. **Physical discrepancy.** Differences against Case 4 include errors in the airflow map, geometry, equal power and airflow assumptions, observation proxy, unmodeled heat and measurement uncertainty. One case cannot identify these effects separately. Do not subtract mesh differences from experimental RMSE or combine them in quadrature without a justified error model.
3. **Surrogate approximation.** Compare future predictions against identical frozen CFD settings using independent synthetic inputs. The provisional review scale of 1 K peak RMSE was recorded before experimental scoring. It follows the existing absolute numerical budget and is smaller than the development case-deletion RMSE. It is an engineering review trigger, not a safety guarantee. Check signed errors, upper-tail underprediction, constraint crossings and fan decisions on synthetic data. Near active constraints, verify recommendations directly with frozen CFD. For educational UQ report how approximation affects means, quantiles and exceedance probabilities. No physical uncertainty distribution can be estimated from these four residuals.

Use development and synthetic training evidence alone for sample locations, polynomial degree, coefficients and decisions to extend the design. Keep the 50 synthetic test simulations independent through final evaluation. Do not encode the individual experimental errors in the design, a correction surface or a safety margin. A later model revision informed by these measurements needs a new development version and fresh independent experimental cases. A future surrogate comparison to these same measurements is a reuse of Case 4 and must be labeled accordingly.

## Primary findings

All four jobs passed the original numerical checks. The larger CPU solid peak increased along the observed load sequence. The setpoints are between development bands and the inlet varies by just 0.025 K. The joint hull refers to all 15 development inputs. The highest load also exceeds the screened calibration power range. Neither a response to inlet temperature nor a causal response to setpoint can be estimated from this trajectory.

| Window | P (W) | Inlet (°C) | S | Joint hull | Screen | Rack (°C) | M1 (°C) | Error (K) |
|---|---:|---:|---:|---|---|---:|---:|---:|
| ss_0014 | 1711.96 | 45.000 | 0.78446 | Outside | Suspected | 94.000 | 104.810 | +10.810 |
| ss_0015 | 1317.00 | 45.000 | 0.79378 | Inside | No apparent | 88.778 | 90.789 | +2.012 |
| ss_0016 | 1030.40 | 45.007 | 0.79967 | Inside | No apparent | 80.733 | 80.724 | −0.010 |
| ss_0017 | 388.68 | 44.982 | 0.81839 | Outside | No apparent | 57.818 | 58.329 | +0.511 |

[Primary predictions and dates](../results/validation_v1/primary.csv) · [All group scores](../results/validation_v1/metrics.csv) · [Peak parity and residuals](../results/validation_v1/parity.pdf) · [Error distribution and positions](../results/validation_v1/distribution.pdf) · [Input dependence](../results/validation_v1/inputs.pdf)

| Peak subset | n | MAE (K) | RMSE (K) | nRMSE | Bias (K) | Max absolute (K) | Max under (K) | R² |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All prescribed powers | 4 | 3.335 | 5.504 | 15.21% | +3.331 | 10.810 | 0.010 | 0.842 |
| No apparent throttling | 3 | 0.844 | 1.198 | 3.87% | +0.838 | 2.012 | 0.010 | — |
| Suspected or strong | 1 | 10.810 | 10.810 | — | +10.810 | 10.810 | 0 | — |
| Indeterminate | 0 | — | — | — | — | — | — | — |

The observed spans are 36.182 K overall and 30.960 K for the three normal windows. The sole flagged observation is suspected, with no strong or indeterminate windows. Its high error coincides with both high power and joint extrapolation. This experiment cannot isolate throttling as its cause. The thermal prediction uses the already observed power. It cannot say how the CPUs would change power as they heat or cool.

### Position, outlet and pressure diagnostics

The normal-window position RMSEs are 2.00 K for CPU1 and 3.24 K for CPU2. Both positions run high relative to their sensor means in all four windows. CPU2 is always hotter in M1. The experimental rack maximum exceeds the CPU2 mean by 2.21–2.39 K in the three normal windows. This partly cancels CPU2 overprediction when scoring the rack maximum. The encouraging peak score alone does not establish correct internal heat transfer.

Modeled outlet temperatures are 4.27–17.10 K below the reported server mean, with 13.68 K RMSE. Missing non-CPU heat and the unknown sensor weighting and placement are plausible contributors. Do not use M1 to predict server-reported outlet temperatures. Modeled pressure drops span 7.15–7.59 Pa. The separate section channel reads 7.98–8.00 in source-labeled Pa. Similar numbers do not establish correspondence.

## Diagnostic execution note

After primary completion, the diagnostic branch in the frozen launcher passed a NumPy scalar to the strict Python-number input validator. It stopped before any measured-flow solve. The [diagnostic adapter](../src/thermal_twin/validation_flow.py) converts these values to native floats and calls the same solver with the same configuration. It does not change precision, units, inputs, eligibility or scores. Use the separate command above. The original freeze is unchanged. The report checks both paths against the original job contract, raw windows and existing screen before scoring.

## Decision by intended use

**CONDITIONAL GO for research.** The four accepted predictions pass the predeclared trajectory check. The three normal windows support continued investigation near this operating band. They cannot establish accuracy throughout the design domain. No parameters or validation rules changed after scoring.

| Use | Decision and conditions |
|---|---|
| Synthetic CFD database | Conditional GO for fixed-power M1 outputs. Version every label with the freeze. Label extrapolation and high-temperature scenarios explicitly. Do not call them reachable steady hardware operating points. |
| Surrogate development | Conditional GO for approximating M1. Check against independent synthetic runs and keep the error budget separate from physical discrepancy. |
| Educational uncertainty quantification | Conditional GO for illustrating input variation and assumptions. No calibrated hardware failure probabilities or real-world coverage guarantees. |
| Cooling-control demonstrations | Conditional GO for offline scenarios with P and inlet supplied externally and S as sole control. Keep the temperature limit externally specified. Verify candidate decisions in CFD and label uncertain feasibility. |
| Operational control, safety and throttling | NO-GO. A single case, substantial high-load discrepancy, outlet mismatch and absent feedback cannot establish an operating margin. |

The near-zero worst underprediction in this case cannot cancel the earlier [development extrapolation miss](calibration.md). Further physical work would need new case groups spanning inlet temperatures, setpoints, loads and transitions, preferably with passage flow and sensor-location evidence. No recalibration or database generation was performed.

### Measured-flow comparison

The tunnel mapping has MAE 2.03 m³/h, RMSE 2.55 m³/h and bias −1.45 m³/h. All eight jobs passed conservation and convergence checks. Maximum absolute mass and energy imbalance fractions were below 1.46 × 10⁻¹¹ and 5.28 × 10⁻¹¹ respectively. Summed run time was 1,078 worker-seconds with two concurrent jobs.

| Window | Mapped / measured m³/h | Mapped peak minus measured-flow peak (K) | Measured-flow peak error (K) |
|---|---:|---:|---:|
| ss_0014 | 318.75 / 317.58 | −0.085 | +10.894 |
| ss_0015 | 322.78 / 323.44 | +0.036 | +1.975 |
| ss_0016 | 325.32 / 327.00 | +0.070 | −0.080 |
| ss_0017 | 333.43 / 338.05 | +0.069 | +0.442 |

Peak RMSE with measured airflow was 5.54 K overall and 1.17 K in normal windows. The mapping changes peaks by less than 0.085 K here and cannot explain the high-load miss. This comparison still assumes equal passage flows. It does not resolve bypass or server-level redistribution.

[Separate diagnostic predictions](../results/validation_v1/measured_flow.csv) · [Error decomposition](../results/validation_v1/decomposition.csv) · [Flow figure](../results/validation_v1/flow.pdf) · [Case 4 comparison](../results/validation_v1/case4.pdf)
