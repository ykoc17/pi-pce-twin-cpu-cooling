# M0 numerical verification

**Decision for manual review.** None of the three grids demonstrates independence of the peak temperature. Freeze [medium M0 v1](../configs/cfd/M0_numerics_v1.json) for controlled development comparisons only. Keep production generation on hold.

## Scope and reproducibility

This study asks how much the solution of the **specified M0 equations** changes with grid spacing, convergence and numerical choices. Experimental validation would ask whether those equations predict real on-die readings and pressure losses. No measured response, held-out history, fit to temperature, synthetic training or final surrogate test entered this study.

We chose two development windows spanning a low and a higher prescribed load and different fan bands. The coarse records are the existing [M0 pipeline cases](../results/cfd_pipeline/manifest.json), with the original completed solver fields behind the recovered manifests used for the 1,000-step checkpoint. The [measured-S mapping](../results/setpoint/model.json) provided both flow rates.

| Window | P (W) | Inlet (°C) | S | Tunnel flow (m³/h) |
|---|---:|---:|---:|---:|
| ss_0008 | 384.735 | 35.009 | 0.607397 | 242.837 |
| ss_0012 | 1,045.273 | 45.000 | 0.688318 | 277.377 |

From the repository root, use the [Linux environment](README.md), OpenCFD v2512, Gmsh and GNU time at /usr/bin/time. Scientific runs can take hours. The first command below after activation runs the verification cases, including isolated performance trials, with no production samples. The other two commands rebuild the evidence from saved fields and tables.

```bash
source .venv-linux/bin/activate
source /usr/lib/openfoam/openfoam2512/etc/bashrc
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m thermal_twin.verification
python -m thermal_twin.verification_report
python -m thermal_twin.verification_plots
```

The [driver](../src/thermal_twin/verification.py) uses the existing checked mesh, M0 dictionaries, physical transformations and solver. The [audit](../src/thermal_twin/verification_report.py) reads actual OpenFOAM fields, regional histories, heat source selection, interface values and signed fluxes. The [plots](../src/thermal_twin/verification_plots.py) read the exported tables. Raw fields and logs remain under runs/cfd/verification and runs/cfd/pipeline. The [review package](../results/verification/) includes JSON summaries and CSVs. On a clean checkout the driver can rebuild missing coarse cases. Reuse completed verification directories only for the same study. Archive the entire study directory before changing settings. The driver deliberately refuses to overwrite a partially completed solver log.

## Equations and iteration strategy

The [M0 model](M0.md) uses forced SST flow with prescribed velocity, constant properties, zero gravity, no radiation, inactive fin zones and fixed volumetric heat sources. Flow therefore does not depend on temperature. For the larger grids we solved the same steady equations in two passes using chtMultiRegionSimpleFoam.

1. Iterate the flow equations with the h linear solve inactive (tolerance 2, zero linear iterations). Its deliberately unsolved residual is excluded. No temperature from this pass is interpreted.
2. Transfer U, p, p_rgh, phi, k, omega, nut and alphat into a separate case on the same grid. With frozenFlow enabled, solve the implicit five-region energy system for 120 steps. Check that internal U, p and phi remain unchanged and audit both passes. The large-grid checkpoints also repeat the energy solve on the preceding flow snapshot to test sensitivity to the remaining flow iteration error.

At ss_0008 the fresh two-pass solve and the energy restart on the existing flow each reproduced the original simultaneous peak to within 1e−6 K. This supports the split specifically for steady M0. Recheck before any physics modification. Temperature-dependent fluid properties, buoyancy or feedback of temperature into power would invalidate this one-way dependency assumption.

## Acceptance criteria

I used the following provisional review thresholds. They are numerical error budgets for development. They have no status as hardware temperature limits.

| Check | Gate | Reason |
|---|---|---|
| Peak grid change | Both ≤1% of the finer rise and ≤1 K | Use abs(ΔT_max) / abs(T_max,fine − T_inlet). A 1 K cap keeps a large rise from hiding a sizeable absolute error |
| Bulk outlet and pressure grid change | ≤0.1 K and ≤1% of finer pressure drop | These outputs probe the overall energy path and momentum loss separately |
| Flow and energy iteration | Initial residuals <1e−5 over the final 100 active iterations | Test persistence across Ux, Uy, p_rgh, k, omega and h. A short-lived residual dip is insufficient |
| Stable quantities | Last 100 peak and volume-mean spans <0.01 K, final two heat writes <0.01 K outlet drift, final 200 flow steps <0.1% pressure drift | Keep iteration effects small relative to grid tolerances |
| Socket drift on the mesh series | Each peak changes <0.1 K over the final 200 flow iterations | A frozen flow can give a flat thermal history while the velocity field is still evolving |
| Conservation | Relative mass error <1e−5, relative energy error <0.1%, each regional mismatch <0.02 W, opposing contact mismatch <0.01 W and temperature jump <0.01 K | Retain the stricter M0 energy gate so the proposed 1% thermal target is not consumed by energy imbalance |

The [conservation table](../results/verification/conservation.csv) includes unsuccessful numerical trials. Energy error is net outward transport divided by the combined CPU source minus one, including inlet conduction and kinetic energy transport. Bulk outlet temperature is mass weighted. Pressure difference is the area-weighted static inlet mean minus the outlet mean. A row marked accepted in the case table passed iterative and conservation checks. The separate [refinement table](../results/verification/refinement.csv) addresses grid independence.

## Spatial discretization

The [matched grids](mesh.md) have 24,232, 96,928 and 387,712 hexahedra. Both active spacings halve at each level, with the same single empty direction. Use r = 2 rather than a three-dimensional cell-count ratio. The fine solve continued from 2,600 flow steps for another 1,200 with the same discretization because both 2,600-step cases missed the flow criteria. The initial snapshots remain in [all cases](../results/verification/all_cases.csv).

| Window | Grid | CPU1 peak °C | CPU2 and overall peak °C | Peak rise K | Outlet °C | Δp Pa | Solver seconds |
|---|---|---:|---:|---:|---:|---:|---:|
| ss_0008 | Coarse | 124.52 | 139.83 | 104.82 | 39.960 | 0.68251 | 247 |
| ss_0008 | Medium | 128.11 | 140.00 | 104.99 | 39.960 | 0.67026 | 901 |
| ss_0008 | Fine | 128.12 | 137.31 | 102.30 | 39.960 | 0.66746 | 7,972 |
| ss_0012 | Coarse | 270.00 | 299.63 | 254.63 | 56.777 | 0.85349 | 215 |
| ss_0012 | Medium | 278.30 | 302.90 | 257.90 | 56.777 | 0.83763 | 907 |
| ss_0012 | Fine | 274.66 | 297.78 | 252.78 | 56.777 | 0.83494 | 7,920 |

The [mesh table](../results/verification/mesh.csv) includes mass and energy errors. The coarse times are historical simultaneous solves. Medium and fine times sum the two solver passes including flow continuation, excluding extra checkpoint audits. Long-running fine jobs included substantial wall-clock delays. The first 2,600 flow steps took about 6,100 elapsed seconds and 4,050 CPU seconds per case. These times are unsuitable for unqualified hardware extrapolation.

![CPU temperature rises and pressure under refinement](../results/verification/mesh.png)

Both windows show a rise in the maximum from coarse to medium followed by a larger decrease to fine. At ss_0008, the first peak change is only 0.16% of rise, but CPU1 changes by 3.59 K and the pressure drop by 1.83%. At ss_0012 the first peak change is 1.27% and CPU1 changes by 8.29 K.

| Window | Medium to fine peak change | Relative to fine rise | Pressure change | Outlet change |
|---|---:|---:|---:|---:|
| ss_0008 | −2.688 K | 2.628% | 0.420% | 0.0000048 K |
| ss_0012 | −5.114 K | 2.023% | 0.322% | 0.0000052 K |

The medium-to-fine pressure and outlet comparisons pass. Neither peak passes. The largest drift in either socket over the final 200 flow iterations was 0.00369 K on fine and 0.00062 K on medium, well below the grid changes. See [flow checkpoints](../results/verification/checkpoints.csv). The six final solutions have maximum absolute mass and energy error fractions of 3.15e−10 and 7.55e−10 or less. The largest active residual over the last 100 steps was 2.49e−6 or less. Conservation supports internal consistency while local heat transfer remains sensitive to spatial resolution.

**No Richardson limit or GCI is reported.** The peaks reverse direction. CPU1 either reverses or changes too little relative to the drift screen. Outlet changes are below the precision floor. The medium-to-fine pressure changes are less than ten times the fine-grid pressure drift, despite meeting the 1% engineering comparison. No quantity provided a reliable three-grid asymptotic sequence.

For the [extrapolation screen](../results/verification/extrapolation.csv), define d1 = coarse − medium and d2 = medium − fine. A candidate needs converged runs, both changes exceeding ten times the observed iteration drift or a 1e−5 resolution floor in the relevant units, same-sign contracting changes, and p = log2(d1/d2) between 0.5 and 1.5. We further require orders within 0.3 across the two windows. The order limits are conservative study choices reflecting first-order upwind transport. Three samples alone cannot prove asymptotic behavior. Where supported, the estimate would be fine + (fine − medium)/(2^p − 1), with a safety factor of 1.25 for fine-grid GCI. Temperatures use rise above inlet. See [NASA's grid convergence guidance](https://www.grc.nasa.gov/www/wind/valid/tutorial/spatconv.html).

## Solver and consistency checks

At ss_0008, [one-factor trials](../results/verification/sensitivity.csv) use the simultaneous coarse baseline or the matching medium baseline. Failed trials remain visible as diagnostics.

| Change | Peak change (K) | Finding |
|---|---:|---|
| Half initial internal speed, inlet unchanged | <0.000001 | Same stationary solution within precision |
| Velocity relaxation 0.65 → 0.55 | −0.037 | Small peak sensitivity. CPU1 changed by +0.157 K |
| Tenfold tighter pressure, field and relative tolerances | <0.000001 | No practical benefit at this point |
| 400 flow iterations | −0.034 | Failed. Worst recent residual 0.00126 and pressure drift 0.00699 Pa despite a close peak |
| 1,600 instead of 1,200 coarse flow iterations | <0.000001 | No material change |
| Momentum linear upwind, coarse / medium | −8.162 / −4.665 | Both converged. The medium sensitivity still exceeds the temperature budget |
| Enthalpy limitedLinear 1, coarse / medium | Excluded | Energy errors about −42% / −75% at 120 iterations |
| Enthalpy 50% blend, coarse / medium | Excluded | Energy errors about −17% / −33% at 120 iterations |

The heat-scheme failures apply to these solver settings and iteration budgets. No universal conclusion about those schemes follows. Keep the robust upwind calculation as a controlled reference. Its numerical diffusion is a remaining source of error.

![Settings and perturbations](../results/verification/sensitivity.png)

In the plot C and M denote coarse and medium. Each [one-sided perturbation](../results/verification/perturbations.csv) changes only one independent input on the coarse grid. Increasing P by 10% raised T_max by 10.48 and 25.46 K respectively. Raising inlet temperature by 3 K raised both peaks by 3 K. These tests reuse the same flow as allowed by constant properties. Increasing S by 0.01 and 0.03 respectively required new flow solutions and reduced T_max by 1.50 and 9.63 K. All six responses passed the local sign checks. The step sizes stay inside the corresponding observed fan bands. These checks do not establish global monotonicity.

## Computational cost

The isolated [benchmark](../results/verification/benchmark_jobs.csv) used one cold staged coarse solve per worker, with verified mesh reuse and no result caching. One batch per width ran on an i7-1165G7 with eight logical CPUs and about 9.7 GiB visible to WSL. Around 7.8 GiB was available before the four-worker trial. Each worker used one serial solver at a time. All seven runs reproduced the same peak and pressure drop. The benchmark includes case copying, dictionaries and both passes. It excludes new mesh generation, postprocessing, retries and queue delays. Times for the separately scheduled grid study include contention.

| Workers | Batch seconds | Jobs/h | Measured / ideal speed-up | Efficiency | Max RSS per solver (MiB) |
|---:|---:|---:|---:|---:|---:|
| 1 | 63.20 | 56.96 | 1.00 / 1 | 100% | 115.1 |
| 2 | 79.97 | 90.03 | 1.58 / 2 | 79% | 115.3 |
| 4 | 111.63 | 129.00 | 2.26 / 4 | 57% | 115.4 |

CPU use was approximately one, two and four logical cores respectively. GNU time measures solver user plus system time and maximum resident memory. Summed individual peaks reached about 460 MiB for four workers, excluding Python, filesystem cache and mesh generation. These separate process peaks give an upper estimate for solver memory alone. The throughput calculation uses the Python monotonic batch timer. GNU time and this timer differed slightly under WSL. Use these as planning estimates from one workload.

![Benchmark and costs](../results/verification/benchmark.png)

### Scenario estimates in hours

The [cost table](../results/verification/costs.csv) rounds up each training and independent test batch separately. It assumes the measured coarse two-pass workload. The unchanged standard pipeline uses simultaneous solves and can take substantially longer.

| Training + independent test | One worker | Two workers | Four workers |
|---|---:|---:|---:|
| 50 + 50 | 1.76 | 1.11 | 0.81 |
| 75 + 50 | 2.19 | 1.40 | 0.99 |
| 100 + 50 | 2.63 | 1.67 | 1.18 |
| 150 + 50 | 3.51 | 2.22 | 1.58 |
| 50 → 75 or 75 → 100, each +25 | 0.44 | 0.29 | 0.22 |
| 100 → 150, +50 | 0.88 | 0.56 | 0.40 |

For medium M0, the two observed staged runs averaged 904.3 solver seconds, giving a rough serialized budget of 25.1, 31.4, 37.7 and 50.2 hours respectively. The corresponding increments are 6.3, 6.3 and 12.6 hours. These estimates use observed times under concurrent load. No medium or fine speed-up is inferred from coarse throughput. For sequential launches, add the individual stage costs since partial batches cannot be combined across decision points. The test set is counted once.

Keep two local workers for routine coarse work and at most two medium jobs with memory checks. Use one fine job by default. Four coarse workers fit this trial, but they have lower parallel efficiency and leave less CPU headroom. The isolated verification driver ran two large flow jobs concurrently with available memory checks during the study. The routine pipeline limits remain unchanged. Repeat benchmarks after changing physics or mesh.

## Provisional freeze and outstanding verification

The [versioned numerical configuration](../configs/cfd/M0_numerics_v1.json) records the scheme and relaxation choices, case hashes, accepted thresholds and hashes of the regional solution and scheme dictionaries. The verification driver checks these against the actual medium cases. Existing production and historical M0 defaults are untouched.

- Use the 96,928-cell medium grid for development comparisons and coarse for rapid diagnostics. Medium uses four times the coarse cell count and one quarter of fine, and took about 15 minutes per solve here. Use fine as a sensitivity reference only. Its peak differs materially from medium even after continuing the flow.
- Retain the tested steady SST, first-order upwind transport, pressure relaxation 0.3, velocity 0.65, k and omega 0.6, energy 1. Keep the pressure, field and relative tolerances at 1e−8, 1e−11 and 0.01. Start from uniform inlet conditions. Use 1,800 flow steps plus 120 coupled energy steps on medium, with the checks above. A fixed count cannot guarantee convergence at other points.
- The fine-grid maximum y+ still reaches 3.80. Investigate near-wall refinement at the bases and wakes, stable higher-order transport and a further systematic refinement sequence before quantifying discretization error. The previously rejected low-flow backflow case remains unresolved. The two windows do not cover the full input domain.
- Repeat mesh, scheme, iteration, conservation and sign checks after significant changes to geometry, fin resistance or heat transfer, heat sources, boundaries or material models. Do not reuse the split solve unless flow independence still holds. No training or test database, calibration, safe-limit inference or experimental validation was performed.
