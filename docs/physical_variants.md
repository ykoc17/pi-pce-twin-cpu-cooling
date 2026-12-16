# Additional physics in the representative passage

**Decision after review (D26).** Continue development with M1. Retain M4b and the other variants for sensitivity work. The auxiliary heat fraction remains uncertain and M4b worsened the CPU gap despite reducing peak error. No model is approved for production.

## Evidence and comparison design

The [fin study](M1.md) established a conservative effective heat exchange in two open zones. The [power split study](power_split.md) found little sensitivity of the peak to measured sharing. We therefore preserve equal P/18 for each socket, the original fins, common constant Cp, SST, adiabatic walls and the three inputs P, inlet temperature and measured S. No workload signal or measured temperature drives a simulation.

Only [development windows](../results/physical/electrical.csv) from cases 1, 2, 3 and 5 enter the electrical investigation. The CFD comparisons reuse ss_0008, ss_0012 and ss_0006 from the power split study. Each comes from a distinct observed power band and passes the existing [throttling screen](workload.md) without a sampled 94 °C event. They cover two experimental cases. Results are descriptive, with no case 4 access or final calibration. All models use the same verified coarse mesh, 1,200 flow and 160 energy steps, tolerances, material and fin parameters. M1 records are reused. The [study](../src/thermal_twin/physical_study.py) runs each modification before permitting the combined comparison.

| Model | Change from M1 | Scenario value | Allowed range and basis |
|---|---|---|---|
| M1 | None | Equal P and Q, ideal contact | Reference |
| M4 | Uniform volumetric air heating | f = 0.5 | 0–1 by definition. Midpoint scenario |
| M4b | Forward-flow-weighted air heating | f = 0.5 | Same heat, no extra continuous parameter |
| M5 | Effective flow factor | η_Q = 0.85 | 0.7–1.3, assumed local sensitivity envelope around unity |
| M6 | Area-specific contact resistance at each socket | R″ = 5 × 10⁻⁵ m² K/W | 0–2 × 10⁻⁴ including the ideal limit. Engineering bracket |
| M7 | M4b plus M6 | Same f and R″ | No retuning or airflow adjustment |

The [configuration](../configs/cfd/physical_variants.json) defines the enabled effects. All new values are assumptions except the coefficients of the empirical **electrical** curve.

## Electricity versus heat in the modeled passage

The [dictionary](../data/raw/DATA_DICTIONARY.csv) reports energy-meter power for nine servers. Let A = total_server_power_W − P, in W. A includes all electrical consumption outside the CPU measurements plus meter and reporting differences. The [Stage I investigation](relationships.md) used all 15 development windows. The repeat analysis fits both those windows and the ten with no apparent throttling, weighting each window equally and withholding complete cases for prediction. The primary metric averages the four within-case RMSEs. [Scores](../results/physical/scores.csv), [predictions](../results/physical/folds.csv) and [fold parameters](../results/physical/fits.json) preserve the distinction. Fold predictions beyond the respective training P bounds are flagged.

| Electrical candidate | All development (W) | Screen negative (W) |
|---|---:|---:|
| Training mean | 315.54 | 287.74 |
| Through origin | 108.56 | 40.72 |
| Linear with intercept | 104.12 | 40.49 |
| Quadratic | 69.52 | 23.02 |

Use the [screened approximation](../configs/cfd/auxiliary.json) for sensitivity runs, with P in W,

$$
g(P)=-210.22311+1.43454448P-0.000350272101P^2.
$$

It is positive and increasing within 384.735294118–1326.76923077 W. Extrapolation is rejected. There are only three clusters of P and the quadratic can effectively represent three band means. Its intercept has no idle-power interpretation. A and P also share measurement error with opposite signs. The grouped comparison supports an approximate electrical relationship within this narrow design.

The derived server-side air heat uses a temperature difference and inferred mass flow. Subtracting P assumes all CPU watts reach that measured air stream. The apparent extra heat is only 8–758 W in the screened windows and varies from about 3% to 69% of the electrical residual. At ss_0008, ss_0012 and ss_0006 it is 59, 562 and 758 W across the rack. The 50% scenarios instead supply approximately 145, 453 and 538 W across nine passages. The disagreement changes sign. No constant fraction is established. Meter boundaries, bypass, other cooling paths, instrument uncertainty and thermal storage could all contribute. The paper's Figure 9 distinguishes electrical and cooling quantities. We have no component calorimetry.

![Development electrical residual and air-side check](../results/physical/electrical.png)

| Possible contribution | Available evidence | Consequence |
|---|---|---|
| Memory | DIMM temperatures, no isolated watts | Load-dependent dissipation could preheat the air. Temperatures cannot set heat rates. |
| Motherboard, chipset and storage | PCH and other temperature channels, no board power partition | Distributed heating near low-speed regions is possible. No supported placement or area. |
| VRMs and power conversion | Meter minus CPU captures losses within its electrical scope | Some may track P. Conversion efficiency and the fraction released inside this passage are unknown. |
| Internal fans | [Paper](../paper.pdf), p. 9, reports two fans per server set to 900 rpm. The dictionary lists tachometers. | Motor losses and fluid work may affect heat and pressure. RPM alone supplies neither motor watts nor fan head. No additional fan source is imposed. The external tunnel actuator is separate. |

For a representative server, add only Q_aux = f g(P)/9 W. The momentum problem is unchanged. For M4 the local rate is Q_aux/V_Air in every air cell including open fin zones. For M4b use

$$
q_i=Q_{aux}\frac{\max(U_{x,i},0)}{\sum_j V_j\max(U_{x,j},0)} \quad [\mathrm{W/m^3}].
$$

M4b approximates distributed energy picked up by forward-moving air. It suppresses direct injection in stagnant pockets and reverse flow. It cannot represent localized component peaks. Both alternatives retain the CPU sources and paired fin exchange. M4 uses a specific scalarSemiImplicitSource on all Air cells. M4b uses the same coded enthalpy option as the fins, with OpenFOAM cell volumes and a logged integral each iteration. Each is included once in the air balance and in the whole-domain denominator P/9 + Q_aux. No solid or fictitious component is added.

## Effective airflow and pressure

M5 applies Q_server = η_Q Q(S)/9 in m³/h, then divides by 3600 and the verified inlet area for velocity. The flow pass recomputes Re, k and ω from that velocity. The run records retain both the original mapped tunnel flow and effective passage flow. A direct-flow diagnostic likewise supplies tunnel flow before scaling. The factor may describe a passage receiving more or less than the mean or flow bypassing the modeled path. It is not a measured bypass fraction. Values above unity cannot apply to all nine passages simultaneously at fixed tunnel flow. There is no network redistribution or fan curve in this model.

The [paper](../paper.pdf), pp. 4–5, describes the rack inlet-to-outlet control. Pages 8–9 give 0–100 Pa, while Table 2 on p. 10 labels the setpoints kPa. The dictionary identifies WT3_SA3 as a server-section differential in Pa. The development means are approximately 2, 4, 6 and 10 in this Pa channel, numerically close to the unconverted setpoint labels. Even 2 kPa exceeds the documented controller range. See the [previous scope audit](setpoint.md#differential-pressure). SA7 and SA8 roles remain unconfirmed. We preserve the source labels, apply no implicit correction and compute **no pressure error**. Modeled pressure is the difference of area-mean static pressures at the ends of one 508 mm passage. Rack pressure taps, other impedances and internal fans are missing from that comparison.

At ss_0012 we combined the M5 change with the earlier one-at-a-time M1 fin perturbations. [Finite secants](../results/physical/secants.csv) use changes divided by the fractional parameter increment, with +50% D, +100% inertial resistance, −50% H and −15% η_Q. Lower flow warms both sockets and lowers pressure drop. Increasing drag also redistributes the flow and warms the sockets, while reducing H changes temperatures strongly at fixed pressure. Only two independent position temperatures are available at this point for four unknowns. The [local response matrix](../results/physical/identifiability.json) has rank two for those temperatures. Even an equivalent pressure channel would give at most rank three here. The peak itself adds no independent constraint when CPU2 stays hottest. This is a local information check. It cannot prove structural non-identifiability across arbitrary multi-point designs. A calibrated passage flow measurement, comparable pressure taps and independent restrictions on H and contact would help. Outlet heating alone confounds heat input and flow.

## Contact treatment

OpenCFD v2512 implements a series resistance in turbulentTemperatureRadCoupledMixedFvPatchScalarField.C through thicknessLayers and kappaLayers. We retain useImplicit true. Both reciprocal CPU-to-base patches describe the same single layer with equivalent conductivity 1 W/(m K) and numerical thickness R″ × 1 W/(m K). Only their ratio enters. There is no added meshed thickness or change to CPU volume.

$$
T_{CPU,w}-T_{base,w}=q''_{CPU\rightarrow base} R''.
$$

The [Parker Chomerics thermal interface catalog, p. 47](https://www.parker.com/content/dam/Parker-com/Literature/Chomerics/cataglogs-and-brochures/Parker-Chomerics-Thermal-Interface-Materials-Catalog.pdf#page=47) gives examples around 0.06–0.13 cm² K/W at specified pressure and temperature, or 6–13 × 10⁻⁶ m² K/W. These illustrate material scales only. The homogenized contact spans 45 mm × 165.1 mm, giving 0.0074295 m² per CPU. Preserving a lumped K/W resistance requires multiplying a physical area-specific resistance by modeled area divided by actual contact area. The actual area, material, preload, aging and spreading resistance are unknown. The 5 × 10⁻⁵ example allows a factor of several in effective area scaling. The upper screen includes a larger area mismatch or poor contact. It is a stress case without a claim about HEATWISE hardware. The corresponding passage resistances are 0.00673 K/W nominal and 0.0269 K/W at the upper end. This contact does not account for a sensor-to-package temperature offset.

Each matched face is checked for equal and opposite flux and the specified jump law. Ideal interfaces retain the previous continuity gate. A zero resistance omits the layer. The independent integrated wall balance remains active.

## Results and selection

[Matched quantities and run IDs](../results/physical/comparison.csv) · [Error summaries](../results/physical/errors.csv) · [Machine-readable evidence](../results/physical/)

The measured rack peaks are 50.35, 84.86 and 92.00 °C in ascending power order. The CFD peak is the maximum of two solid cell peaks. The rack value is the maximum of 18 time-averaged on-die readings. For CPU1 and CPU2 errors we compare each calculated peak with the nine corresponding sensor means averaged by position, provisionally assigning CPU1 upstream. The gap is CPU2 minus CPU1. The table gives unweighted three-window MAEs. The error file also provides signed biases and equal-case mean RMSE. These comparisons use full-development mappings and cannot serve as independent validation.

| Variant | 385 W peak (°C) | 1,045 W peak (°C) | 1,327 W peak (°C) | CPU1 MAE (K) | CPU2 MAE (K) | Rack MAE (K) | Gap MAE (K) | Mean solver s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| M1 | 45.05 | 70.15 | 70.59 | 12.07 | 10.44 | 13.81 | 1.63 | 104 |
| M4 | 46.64 | 74.51 | 76.76 | 9.55 | 6.40 | 9.77 | 3.15 | 105 |
| M4b | 46.47 | 74.04 | 76.10 | 9.77 | 6.83 | 10.20 | 2.94 | 98 |
| M5 | 46.18 | 72.80 | 74.67 | 11.05 | 7.82 | 11.19 | 3.23 | 81 |
| M6 | 45.19 | 70.54 | 71.07 | 11.73 | 10.10 | 13.47 | 1.63 | 98 |
| M7 | 46.61 | 74.42 | 76.58 | 9.43 | 6.49 | 9.87 | 2.94 | 102 |

All configurations underpredict the two measured position means and rack maximum. All overpredict the CPU gap. The downstream CPU remains hotter. At the highest power M7 still falls 15.42 K below the rack reading. The aggregate error reductions do not establish which physical mechanism is responsible.

![Changes from M1](../results/physical/effects.png)

**Auxiliary placement.** M4 has the smallest rack MAE, but puts the same volumetric watts into almost stagnant air as into the main stream. It produces a hot spot around x = 427–429 mm, y = 0.25 mm just past the second base, with cell speeds below 0.003 m/s. About 2.8–3.6% of the air volume exceeds the CPU peak. At 1,045 W M4 and M4b add 50.36 W to one passage and both yield 61.88 °C at the outlet. Their maximum air temperatures are 81.86 and 73.49 °C. These differences arise from source placement in unresolved regions. A real localized heat source could heat air above a CPU temperature, but its existence in this wake is unsupported. M4b removes this artifact at all three points while retaining distributed heating. Its rack error improvement comes with a worse socket gap, so use it as a bounded scenario.

![Placement at 1,045 W](../results/physical/placement.png)

**Airflow.** M5 raises the peak by 1.13–4.08 K. The three modeled pressure drops change from 5.03, 5.96 and 4.76 Pa to 4.09, 4.84 and 3.88 Pa. All other variants retain nominal pressure at the same operating point because their modifications affect only energy. The larger CPU gap and unresolved measurement scope argue against adopting an adjustable flow factor in the reference.

**Contact and combination.** M6 raises the peak by 0.14–0.49 K and shifts both sockets almost equally, at unchanged total heat. M7 was run after the isolated cases and combines the more plausible of the two source placements with contact resistance while keeping η_Q = 1. Compared with M4b it gains just 0.34 K in mean absolute rack discrepancy. This does not justify an additional fitted coefficient. Keep an engineering contact value only if independently characterized.

![Position errors](../results/physical/sockets.png)
![Pressure and CPU gap](../results/physical/flow.png)

**Numerics and cost.** All 18 comparison records passed the inherited [M1](M1.md) pipeline gates. Maximum absolute mass and energy imbalance fractions were below 3 × 10⁻¹¹ and 6 × 10⁻¹¹. Maximum regional imbalance was below 6 × 10⁻⁹ W, final 100-step active residual below 1.7 × 10⁻⁸ and CPU temperature span below 5 × 10⁻¹⁰ K. The largest finite-contact law residual was below 3 × 10⁻¹¹ K and opposing flux mismatch below 2 × 10⁻⁹ W/m². Numerical consistency does not verify physical accuracy. This is a coarse-grid comparison. Recheck mesh and scheme sensitivity for any retained modification, especially near the wake.

Solver times charge one flow and one heat solve including compilation per observation, even when reusing identical rendered flow inputs. M4, M4b, M6 and M7 reuse M1 flow. M5 requires a distinct flow solution. The recorded heat passes averaged 18–27 s by variant. Actual attempt times differ with cache reuse and concurrent load. These measurements do not support a computational speed ranking.

## Reproduction

Use the [M1 Linux environment](M1.md), archived M1 fields and the previous [power comparison](power_split.md). If local CFD fields are missing, regenerate the paired M1 cases first. To avoid opening reserved targets, run only the listed development and CFD tests.

```bash
source .venv-linux/bin/activate
source /usr/lib/openfoam/openfoam2512/etc/bashrc
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -m thermal_twin.auxiliary
python -m thermal_twin.physical_study
python -m thermal_twin.physical_study --combined
python -m thermal_twin.physical_report
python -m pytest -q tests/test_physical.py tests/test_power_split.py tests/test_cfd_pipeline.py tests/test_m0.py tests/test_m1.py tests/test_verification.py
```

For individual jobs the shared interface accepts, for example, `cfd.run(P_W=1000, T_inlet_C=35, S_fraction=.6, variant="M5", physical={"effects":{"eta_Q":.95}})`. Use air_heat_fraction on M4, M4b or M7 and contact_m2K_W on M6 or M7. Keep the standard P, inlet and S order. Any new development validation fold must refit the electrical and airflow mappings on that fold's training cases. No production, calibration or held-out scoring is included.
