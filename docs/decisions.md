# Design decision register

Version 1 · 13 December 2026 · experimental baseline before CFD

| ID | Status | Decision and reason | Review trigger |
|---|---|---|---|
| D01 | Adopted | Retain the raw, processed, geometry, analysis and results paths. Export separate case tables under data/derived to preserve reproducibility and historical references. | New source release or changed schema |
| D02 | Adopted | Use CPython 3.12 with a separate Linux environment and pinned dependencies. Windows binaries are platform-specific. | Python or dependency upgrade |
| D03 | Frozen | Preserve 19 observations and their global identifiers. Select the hottest interval-mean CPU for a static response. Sensor switching can make the mean instantaneous maximum larger. | New validation campaign or versioned selector study |
| D04 | Frozen | Use the three independent model coordinates P, T_inlet and raw F. Keep measured airflow and individual loads as supporting observations. Total CPU power excludes the remaining electrical demand of the servers. | New instrumentation or revised system boundary |
| D05 | Adopted | Compute auxiliary electrical power by matched subtraction. Component loads and the fraction entering the air remain unknown. | Separate metering or supported energy balance |
| D06 | Frozen for new studies | Reserve case 4. Preserve both endpoint fan bands for development and assess the missing intermediate band. Classify marginal and joint coverage separately. | Final scoring or change of experimental campaign |
| D07 | Open | Confirm fan units, commandability, airflow scope, pressure units, bypass and per-server flow before specifying boundary mappings. | Data-owner confirmation and development-only checks |
| D08 | Open | Establish how a two-CPU geometry represents the hottest of 18 sensors. Determine load allocation, effective width, fin closure and sensor comparison. | Physical model design review before calibration |
| D09 | Open | Agree numerical and experimental tolerances from intended use and measurement evidence. No acceptance threshold has been inferred from historical errors. | Before CFD model comparison |
| D10 | Selected on development cases | [Tunnel airflow mapping](airflow.md) Q = 484.444594 F^(1/3) − 68.069695 m³/h on raw F in [0.120, 0.766]. Mean case RMSE 3.47 m³/h. Positive and increasing, with an empirical offset, gaps and within-case residual trends. Case 4 remains reserved. | New bands, unit clarification, changed tunnel or flow allocation |
| D11 | Offline estimate | [Fan setpoint](relationships.md) S = −0.121045 + 1.133395 F^(1/3) on 0.120–0.766. Fractional association only. | Verify actuator semantics and response |
| D12 | Open | [CPU allocation](relationships.md) Compare equal and constant 0.53248 shares. Strong frequency association depends on three hot windows. No final split. | Confirm socket ordering and thermal feedback |
| D13 | Open | [Auxiliary power](relationships.md) Compare linear and quadratic electrical scenarios. Meter and air-side heat differ by 208–557 W. No heat fraction selected. | Independent balance and source-location evidence |

Changes to frozen decisions require a new version, rationale, affected data and study IDs, and a record of any held-out information already consulted. See the [validation protocol](validation.md).
