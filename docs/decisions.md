# Design decision register

Version 2 · 15 December 2026 · experimental baseline before CFD

| ID | Status | Decision and reason | Review trigger |
|---|---|---|---|
| D01 | Adopted | Retain the raw, processed, geometry, analysis and results paths. Export separate case tables under data/derived to preserve reproducibility and historical references. | New source release or changed schema |
| D02 | Adopted | Use CPython 3.12 with a separate Linux environment and pinned dependencies. Windows binaries are platform-specific. | Python or dependency upgrade |
| D03 | Frozen | Preserve 19 observations and their global identifiers. Select the hottest interval-mean CPU for a static response. Sensor switching can make the mean instantaneous maximum larger. | New validation campaign or versioned selector study |
| D04 | Superseded by D14 | Use the three independent model coordinates P, T_inlet and raw F. Keep measured airflow and individual loads as supporting observations. Total CPU power excludes the remaining electrical demand of the servers. | New instrumentation or revised system boundary |
| D05 | Adopted | Compute auxiliary electrical power by matched subtraction. Component loads and the fraction entering the air remain unknown. | Separate metering or supported energy balance |
| D06 | Frozen for new studies | Reserve case 4. Preserve both endpoint fan bands for development and assess the missing intermediate band. Classify marginal and joint coverage separately. | Final scoring or change of experimental campaign |
| D07 | Open | Confirm fan units, commandability, airflow scope, pressure units, bypass and per-server flow before specifying boundary mappings. | Data-owner confirmation and development-only checks |
| D08 | Open | Establish how a two-CPU geometry represents the hottest of 18 sensors. Determine load allocation, effective width, fin closure and sensor comparison. | Physical model design review before calibration |
| D09 | Open | Agree numerical and experimental tolerances from intended use and measurement evidence. No acceptance threshold has been inferred from historical errors. | Before CFD model comparison |
| D10 | Historical comparison | [Tunnel airflow mapping](airflow.md) Q = 484.444594 F^(1/3) − 68.069695 m³/h on raw F in [0.120, 0.766]. Mean case RMSE 3.47 m³/h. Positive and increasing, with an empirical offset, gaps and within-case residual trends. Case 4 remains reserved. | New bands, unit clarification, changed tunnel or flow allocation |
| D11 | Historical association | [Fan setpoint](relationships.md) S = −0.121045 + 1.133395 F^(1/3) on 0.120–0.766. Fractional association only. | Verify actuator semantics and response |
| D12 | Open | [CPU allocation](relationships.md) Compare equal and constant 0.53248 shares. Strong frequency association depends on three hot windows. No final split. | Confirm socket ordering and thermal feedback |
| D13 | Open | [Auxiliary power](relationships.md) Compare linear and quadratic electrical scenarios. Meter and air-side heat differ by 208–557 W. No heat fraction selected. | Independent balance and source-location evidence |
| D14 | Adopted | [Measured S migration](setpoint.md) Use P, inlet and measured fractional setpoint. Preserve all original windows and case 4. Q(S) is a power law fitted to cases 1, 2, 3, 5. | Independent fan actuation and off-band testing |
| D15 | Superseded by D17 | Treat S as a simulated decision and inlet temperature as a disturbance. Penalize S in watt-equivalent effort. Pressure remains a secondary observable. | Verify pressure units, taps, commandability and objective weight |
| D16 | NO-GO | [Workload migration](workload.md) No command log, ambiguous utilization scaling, three screened bands and 174 W interior interpolation RMSE. Keep external P. | Command telemetry, verified onset and a thermal error budget |
| D17 | Adopted architecture | Minimize S only under a proposed thermal risk constraint. P and inlet are external disturbances. No workload authority. | Before operation verify limits, forecast horizon, tracking, uncertainty and feasibility |
| D18 | Mesh review | [Structured section](mesh.md) with one empty direction, five regions and two inactive air zones. Keep the 165.1 mm depth provisional. No change to CAD. | Confirm width, flow split, socket correspondence, fin closure and thermal convergence |
| D19 | Planned | After CFD validation start with 50 training runs. Increase the cumulative count to 75, 100 or 150 only as needed using development evidence. Reserve 50 independent simulations exclusively for final surrogate testing. | Define sampling, stopping and acceptance criteria before generation |
| D20 | Numerical baseline | [M0](M0.md) uses steady SST, prescribed CPU power, equal allocation, inactive fins, ideal contact and common Cp for conservative implicit enthalpy coupling. Require regional balances alongside residuals. Use two solid peaks as uncalibrated proxies. | Review grid, transition, wall resolution, effective fins and observation model before physical inference |
| D21 | Adopted for commissioning | [CFD automation](cfd_pipeline.md) isolates attempts, stores failures, checks conservation and reuses successful jobs within partitions. Freeze ordered designs and keep test points separate. | Revisit the outlet treatment before admitting reverse flow. Validate resource budgets and the physical model before production |
| D22 | Provisional, development only | [M0 numerical verification](numerical_verification.md) freezes medium upwind controls for comparisons. The 2.63% and 2.02% peak-rise changes fail the grid target. No production grid or GCI accepted. | Reverify after physical changes and before database generation |

Changes to frozen decisions require a new version, rationale, affected data and study IDs, and a record of any held-out information already consulted. See the [validation protocol](validation.md).
