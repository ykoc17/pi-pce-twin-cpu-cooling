# HEATWISE thermal twin — repository audit and implementation plan

Manual review draft · 13 December 2026 · working tree based on Git `62fd267`

## Decision summary

Keep the experimental pipeline and use its 19 observations for grouped calibration and validation. Build a separate, verified CFD pipeline to supply temperature labels for both surrogate fits. Preserve the measured-only fit as a benchmark. Defer production simulations until the airflow mapping, heat allocation, fin closure and sensor comparison have passed review.

The public model is **T_max = g(P, T_inlet, F)**. All three coordinates must be independently specifiable. Airflow, individual CPU loads, pressure, workload, geometry and calibration parameters stay internal. The experiments couple inlet and fan settings. Statistical independence is a possible design assumption for PCE and sensitivity analysis, with limited experimental support for many combinations.

| Quantity | Existing column | Meaning |
|---|---|---|
| P | `total_cpu_power_W` | Reported sum over 18 CPUs, W |
| T_inlet | `server_inlet_air_temp_tunnel_C` | Measured upstream air temperature, °C. Convert to K at the CFD boundary |
| F | `tunnel_fan_power_raw` | Original tunnel signal, unit unverified. Preserve values and ordering |
| T_max | `equilibrium_max_cpu_temp_C` | Maximum over the 18 interval-mean CPU readings, °C |

**Evidence boundary.** This is a static working-tree inspection with local executable help checks, file integrity checks and review of existing evidence. All performance and selection numbers below come from saved artifacts. No environment installation, test suite, preprocessing, CAD regeneration, meshing, solver run or model fit was performed. No existing files were changed. Suggestions below are prospective.

## 1. What is here

| Location | Function and disposition |
|---|---|
| [README](README.md), [packaging](pyproject.toml), [lock](requirements-lock.txt) | Current measured-data workflow, Windows setup and CLI. Keep as historical instructions until a Linux workflow is verified. |
| [configs](configs/) | Python schema constants, frozen threshold and model configurations, example scenario JSON. Retain the three-column order in data_config.py. |
| [src/thermal_twin](src/thermal_twin/) | Installed package and CLI. `inspect` uses data.py, `audit` uses audit.py, `preprocess` uses preprocessing.py, `inputs` uses inputs.py and input_models.py. Companion plotting modules separate presentation from calculations. Keep these entry points and add new commands. |
| [scripts](scripts/) | review_preprocessing.py provides an independent interval check. fit_monotonic_pce.py wraps the measured benchmark. review_physics_training.py and build_presentation_evidence.py support historical analyses and slides. Keep their output locations separate from new runs. |
| [tests](tests/) | pytest coverage for CLI, schema, audit, selection, input models, physical rule, validation and constrained PCE. Preserve regression fixtures and use separate integration tests for OpenFOAM. No project notebooks found. |
| [data](data/) | One air time series, CASES.csv, DATA_DICTIONARY.csv, source README and one processed table. The wider source release describes two hybrid files and a curation script absent here. These are unnecessary for the air-only scope. Original spreadsheets and finer time series are unavailable here. |
| [geometry](geometry/) | New, untracked CAD assets and assumptions. Preserve the five substantive files under version control after review. |
| [presentation](presentation/) | Full and shortened LaTeX decks, PDFs, figures, notes, build scripts and RWTH style material. Treat copied figures and slide evidence as snapshots. |
| [results](results/) | Historical reports, manifests, figures, diagnostics and fit artifacts. Preserve paths to avoid breaking evidence links. Never glob this tree for training labels. |
| build/lib, src/*.egg-info, .venv, .tmp, caches | Generated package copies, Windows environment, old test directories, UQLab inspection and slide iterations. Exclude from discovery and imports. Review before any cleanup. |

Git initially showed 113 modified, 9 deleted and 27 untracked entries with normal directory grouping. Ignoring end-of-line whitespace leaves README additions and prior deletions in the tracked diff. Keep the working tree intact. Record actual input hashes alongside Git revisions. Review line-ending policy separately because byte hashes can change. Windows `:Zone.Identifier` files occur in raw data, geometry and presentation directories. Use explicit allowlists for ingestion.

### Presentation and evidence reconciliation

Reviewed the text of the [shortened PDF](presentation/heatwise-thermal-twin-shortened/pdf/heatwise-thermal-twin-shortened.pdf) dated 1 December 2026 against its section sources and representative saved figures. The main talk explains why detailed simulation was deferred, the 19 settled observations, shape constraints, case-wise testing, coefficient UQ and a proposed control loop. Appendices A–C document sparse coverage, threshold sensitivity, conditioning and corner constraints. D–F outline conditional moments, optimization and outlook. The talk describes comparison as planned. The working tree includes a completed preliminary measured-only comparison. Neither establishes CFD accuracy. The new workflow changes the source of training labels and adds independent checks of the simulator and surrogate.

- [Audit](results/audit/report.md) and [figures](results/audit/figures/) cover sensor traces, coverage, correlations and fan versus airflow. The latter shows separated bands. The deck reports 31 occupied cells out of 125. High fan settings were seen around 45 °C. Interpolating each marginal separately does not imply joint support.
- [Inputs](results/inputs/report.md) and [example scenario](results/inputs_example_scenario/) distinguish independent uniforms from an optional Gaussian copula with Nataf transforms via UQLab.py. Histograms, QQ plots, candidate densities and joint plots describe sampling assumptions. These modules do not supply a CFD boundary mapping. Existing accepted-mean bounds are P 384.735–1786.226 W, inlet 25–45.056 °C and F 0.121636–0.730571. Treat these as descriptive bounds. Approve a physical domain independently before design.
- [Measured PCE](results/monotonic_pce/report.md) uses normalized Legendre products, total degree 1 or 2, ordinary least squares or constrained SLSQP with analytical derivatives. Nonnegative P and inlet slopes and nonpositive F slope give 24 corner inequalities. Affine derivatives make this sufficient throughout a rectangular box for those degrees. Outer leave-one-case-out predictions use inner case-wise degree selection and training-only scaling. [Saved pooled RMSE](results/monotonic_pce/metrics.csv) is 5.76 °C ordinary and 5.55 °C constrained. Both final fits selected degree one. The held-out plot and limited groups warrant caution about improvement.
- [Legacy physics](results/physics/report.md) fits T_inlet + offset + P K (F/F_ref)^(-gamma) by bounded least squares with training-median F_ref. [Training review](results/physics_training_review/report.md) explores fold-specific Sobol check points with zero physics-loss weight. Keep physics.py, physics_validation.py, plots and `fit-physics` for comparison only. These points have no CFD provenance.

## 2. Experimental dataset and selector

[Raw CSV](data/raw/ocp_air_cooling_5min.csv) spans 31 October to 5 November 2024 in unspecified local time. The saved audit reports 1,333 × 219, 325 missing cells, 25 unlabeled transitions, strictly spaced five-minute timestamps and no duplicate timestamps. The [source notes](data/raw/README.md) leave sampling versus averaging unclear. Case labels were derived from sustained setpoints. Preserve order and source times.

[Selector](src/thermal_twin/preprocessing.py) and [defaults](configs/preprocessing_config.py) implement the following procedure.

1. Restrict to cases 1–5 with finite P, inlet and F. Split at exclusions, case changes and cadence breaks. No resampling or imputation.
2. Within blocks compare stable median levels in two 15-minute windows separated by a 15-minute guard. Step limits are 80 W + 4% of the larger absolute power median, 1 °C and 0.06 raw F. Optional mean utilization supplies a 10 percentage-point workload marker with 10-point range limit. Consolidate nearby detections within 30 minutes by strength, then earliest tie. CPU temperatures and DP do not define load changes.
3. Discard the first 20 minutes of each candidate. Require at least 30 minutes elapsed after discard, seven consecutive complete samples minimum.
4. Check every sliding 30-minute window and the entire interval. Peak-to-peak limits are 40 W + 4% of absolute mean power, 1 °C inlet and 0.025 + 3% of absolute mean F. Each CPU must pass sample SD ≤1 °C, range ≤3 °C and absolute fitted drift ≤0.08 °C/min locally and ≤0.03 °C/min globally. Sensor gaps interrupt eligibility.
5. Keep the longest admissible span per candidate, earliest on ties. Average each input and each CPU over that span, then take the largest CPU mean. Keep hottest identity, dispersion, drift and mean instantaneous maximum for diagnostics. Reversing the max and mean changes the target.

| Case | Labeled rows | Candidates | Accepted | Rejected | Retained samples |
|---|---:|---:|---:|---:|---:|
| 1 | 249 | 5 | 4 | 1 | 60 |
| 2 | 304 | 5 | 4 | 1 | 116 |
| 3 | 237 | 5 | 5 | 0 | 108 |
| 4 | 304 | 5 | 4 | 1 | 92 |
| 5 | 209 | 5 | 2 | 3 | 45 |

The [19-row output](data/processed/steady_state.csv) and raw CSV both match the SHA-256 values in the [preprocessing manifest](results/preprocessing/manifest.json). [Row and period diagnostics](results/preprocessing/) and case selection plots retain the lineage. The [existing independent review](results/preprocessing_review/report.md) enumerated candidate intervals. [Threshold changes](results/preprocessing_review/threshold_sensitivity.csv) yielded 14–18 observations in stricter scenarios. Stability at this cadence leaves equilibrium uncertainty. Keep the selector frozen for the first comparison and report sensitivity separately.

## 3. WSL readiness

| Probe | Observed state |
|---|---|
| Platform | Ubuntu 24.04.5 LTS, kernel 5.15.167.4-microsoft-standard-WSL2. Native Linux workspace. Git 2.43.0 works. |
| Python | /usr/bin/python3 3.12.3 works, pip 24.0, venv and ensurepip import. Bare python resolves to a broken /mnt/c/Users/ASUS/.pyenv/pyenv-win/shims/python. The existing .venv uses Windows Miniconda Python 3.13.13, Scripts and Lib. |
| Linux packages | NumPy 1.26.4, SciPy 1.11.4, Matplotlib 3.6.3 and setuptools 68.1.2 are below project/build minima. pandas, scikit-learn, uqlab, quadprog and pytest absent from the queried Python package list. |
| Project requirements | Python ≥3.12, setuptools ≥77 and <83 for build, NumPy ≥2.1 and <3, pandas ≥3.0.3 and <4, SciPy ≥1.17.1 and <2, scikit-learn ≥1.5 and <2, Matplotlib ≥3.10.9 and <4, uqlab 0.800, dev pytest ≥8.3 and <10. Windows lock includes quadprog. Linux resolution and binary compatibility remain untested. |
| OpenFOAM | **OpenCFD OpenFOAM.com v2512**, Debian package 2512.0-2, build _bd2b6720-20260127, linux64GccDPInt32Opt, 32-bit labels, 64-bit scalars. Runtime, source, dev, tools and tutorials installed under /usr/lib/openfoam/openfoam2512. |
| Commands | blockMesh, checkMesh, splitMeshRegions, chtMultiRegionSimpleFoam and chtMultiRegionFoam each returned v2512 help. Use the steady solver first and the transient solver for time-dependent checks. mpirun and gmsh are on PATH. foamVersion and foamMultiRun were absent. Version evidence comes from dpkg, environment and executable banners. |
| Supporting tools | FreeCAD and lualatex were absent on PATH. No pdftotext executable. PDF inspection used embedded text streams and TeX sources. CAD GUI and slide rebuilding are optional for a structured mesh. |

**First environment milestone.** In VS Code Remote WSL create a separate Linux environment outside the tracked tree with python3 -m venv, select its bin/python and install the editable project with dev dependencies. Verify imports, pip check, pytest and CLI help, then capture a Linux lock. Check UQLab and quadprog availability early. Even the measured PCE currently imports inputs → input_models → uqlab. If necessary isolate optional distribution imports while preserving tests. Never activate the Windows environment in WSL.

Use the repository root for relative defaults. Historical manifest paths use backslashes. Preserve them as evidence and write future paths relative to a run root in POSIX form. README and review scripts contain PowerShell examples. VS Code tasks already override python with python3 on Linux for deck builds. The builders have Windows MiKTeX fallbacks. The FreeCAD macro uses GUI calls and writes to the user home directory.

The current shell has OpenFOAM loaded via ~/.bashrc. For batch jobs source `/usr/lib/openfoam/openfoam2512/etc/bashrc` explicitly in a controlled shell, verify the expected version and pass the environment to child processes. Verify a copied installed tutorial such as `$FOAM_TUTORIALS/heatTransfer/chtMultiRegionSimpleFoam/cpuCabinet` in scratch before relying on solver execution. Help checks establish availability only.

## 4. Geometry and physical decisions

[Geometry notes](geometry/HEATWISE_geometry_notes.txt), [macro](geometry/Build_HEATWISE_2D.FCMacro) and STEP records describe a preliminary XY section in mm. HEATWISE_2D.step contains five face records. HEATWISE_fin_zones.step supplies separate overlapping references. The FCStd document XML contains Air, CPU1/2, SinkBase1/2 and FinZone1/2 objects. Its existence postdates or supplements the note about an unexecuted macro. CAD validity and correspondence still need independent checks.

- Flow is +X in a 508 × 40 mm channel. CPU centers along x are 240 and 380 mm. CPUs are 45 × 4 mm at y=0, bases 90 × 4 mm at y=4 mm and fin envelopes 90 × 24 mm at y=8 mm. Verify reported areas of 19,240 mm² air, 180 mm² per CPU and 360 mm² per base against CAD and mesh. Check axis orientation, gaps, matching faces and CPU–base contact.
- Build a conformal blockMesh partition from reviewed dimensions with geometry regression checks against STEP. Use one cell through depth and empty front/back on all regions. Convert mm once. Split into air and four solids with named coupled interfaces. Preserve two fin cell zones in air. Do not double-count the fin envelopes as solid volumes. Check zone survival after splitting.
- The provisional effective width W = 0.1651 m is a board reference. Under equal flow to nine servers without bypass and tunnel Q in m³/h, U = Q / (3600 × 9 × W × 0.040). For mesh depth d and equal power allocation each modeled CPU receives (P/18) d/W watts, giving q''' = (P/18)/(0.045 × 0.004 × W) W/m³. Verify integrated source and mass flow against the represented fraction. Confirm that the solver source acts on its actual energy variable with correct dimensions. Test invariance to arbitrary d. Do not inject total rack power into each solid.
- Resolve Winterfell versus Leopard V3.1 identity, clear flow area, bypass and recirculation, heat-sink material and fin dimensions, CPU package and contact resistance, board and wall heat paths, non-CPU power, inlet profile, air properties, buoyancy, radiation and turbulence assumptions. Document evidence, bounds and which parameters can actually be identified. No material database, measured CAD verification or closed fin heat-transfer model is supplied here.

### Two decisions that govern experimental validity

**Fan mapping.** The [dictionary](data/raw/DATA_DICTIONARY.csv) identifies venturi `tunnel_airflow_m3_h` and per-CPU power channels. Server fans were reportedly fixed at 900 rpm. F is the tunnel signal. The [saved audit](results/audit/report.md) reports labeled Pearson correlations 0.984 for F versus Q and 0.838 for inlet versus F. CASES.csv says kPa while measured pressure is documented in Pa and the audit displays Pa. Confirm pressure units, airflow scope and reference conditions with the data owner before using pressure as a boundary or fit target.

Join raw values by case and exact accepted time membership, checking counts and timestamps. Store an auxiliary mapping table keyed by observation ID. Compare a simple positive monotone Q(F) against a parsimonious temperature correction Q(F,T_inlet) only if grouped evidence warrants it. Check residuals within bands, held-out bands, units, extrapolation and uncertainty. Compare equal power sharing against observed CPU fractions with nonnegative weights summing to one over 18 CPUs. Freeze maps learned from training groups. Never require observed Q or individual power at inference. Use measured Q only in separately labeled diagnostic runs. Check whether F can actually be commanded before optimization.

**Temperature observation.** A two-CPU slice cannot automatically predict a maximum across nine heterogeneous servers. Save volume means, peaks, defined sensor proxies and identities separately. Compare individual CPU readings with matched sensor proxies before comparing maxima. Prefer nine applications of the same two-CPU model with frozen server-specific splits if supported, then take the maximum of the 18 predicted settled sensor values. Alternatively validate a representative-server correction on withheld groups and quantify its uncertainty. A hottest mesh cell may be grid-sensitive and has a different physical meaning. Block production labels until the observation operator is approved. Check throttling, saturation and possible feedback between temperature and measured P.

## 5. Minimal extension and configuration

Keep existing modules and CLI defaults. Suggested additions are shown below. New subpackages require extending the explicit setuptools package list or configuring discovery and testing an installed wheel. Include templates as package data or resolve a declared repository template root.

```text
configs/cfd/                 base.json, variants/, meshes/, studies/
configs/experiments/         split plans, design bounds, metrics and acceptance rules
src/thermal_twin/mappings.py interval joins, airflow and power allocation
src/thermal_twin/cfd/        config, geometry, mesh, render, runner, extract, checks
src/thermal_twin/studies/    verification, variants, calibration, design, validation
src/thermal_twin/synthetic.py schema, provenance, split and quality filters
src/thermal_twin/surrogate/  synthetic fitting, evaluation, sensitivity, UQ, optimization
cfd/templates/v2512/         0/<region>, constant/<region>, system/<region>, shared files
data/derived/                mapping tables and experimental split IDs
data/synthetic/<release>/    design, accepted labels, failures and immutable manifest
runs/cfd/<run_id>/           generated cases, logs, fields and restart state, ignored
results/<stage>/<study_id>/  compact metrics, figures, decisions and manifests
tests/cfd/                   unit fixtures, rendering checks and opt-in solver tests
```

Use JSON plus typed validators to match existing conventions. Resolve base → variant → mesh → study → operating point with explicit overrides, reject unknown keys and incompatible combinations, and persist the resolved configuration. Example design sketch only, with unresolved fields deliberately blocking execution.

```json
{
  "schema_version": 1,
  "distribution": "OpenCFD-v2512",
  "solver": "chtMultiRegionSimpleFoam",
  "geometry": {"source": "geometry/HEATWISE_2D.step", "fin_zones": "geometry/HEATWISE_fin_zones.step", "depth_m": 0.1651},
  "mesh": {"family": "conformal_blocks", "level": "medium", "nz": 1},
  "physics": {"variant": "base_only_debug", "flow_regime": null, "materials": null, "contact": null, "wall_model": null},
  "mapping": {"flow_id": null, "power_id": null},
  "point": {"total_cpu_power_W": null, "server_inlet_air_temp_tunnel_C": null, "tunnel_fan_power_raw": null},
  "observation_id_rule": null,
  "verification_policy": null,
  "production_eligible": false
}
```

Separate named material, boundary, source, numerical scheme, convergence and output profiles. Each variant declares required dictionaries, source terms, permitted solvers and diagnostics. Validate against installed v2512 tutorial layouts. Specify velocity or mass flow with inlet temperature and compatible outlet pressure/backflow, no-slip walls, explicit exterior thermal conditions and coupled heat flux at all contacts. Avoid imposing measured flow and pressure drop simultaneously.

| Variant | Use and required evidence |
|---|---|
| Base only | Debug region coupling, heating and balances. Exclude from production. |
| Porous drag only | Isolate pressure-drop effects. Missing fin heat exchange prevents production use. |
| Porous drag plus effective fin exchange | Candidate reduced model. Specify directional resistance and conservative base-to-air heat exchange, with equal and opposite heat rates. Test against limiting cases and independent pressure and temperature data. |
| Higher fidelity reference | Consider separate fin-solid and air temperatures with interphase exchange, or a resolved representative fin calculation. Assess additional code and identifiability before committing. A stock solver's help output does not establish support for this closure. |

Vary one assumption at a time initially, then test selected interactions on common operating points. Compare laminar and turbulence treatments using Reynolds estimates, near-wall resolution and observable error. Keep calibration, grid level and physics choices explicit. Prevent a mesh change from silently becoming a different physical model.

**Run lifecycle.** Validate → render → blockMesh → splitMeshRegions → checkMesh for each region → verify zones and interfaces → solve → extract → quality gate → publish. Record command arguments, working directory, return code, timeout, stdout/stderr, residual histories and termination reason. Hash resolved values, template and CAD bytes, maps, solver build and code snapshot. Isolate attempts, retain failures, resume only matching completed runs and publish atomically. Limit WSL concurrency by measured memory, storage and core demand. Retain full fields for verification and selected cases, compact diagnostics for every point.

## 6. Implementation sequence and release gates

1. **Experimental baseline.** Reproduce the current tests and selection in isolated output paths under Linux. Compare IDs, exact intervals, 18 means, targets and diagnostics against saved files, distinguishing serialization differences. Freeze data hashes, sensor uncertainty assumptions and case partitions. Review missingness, excluded periods and selection bias.
2. **Mappings.** Implement the joins and grouped comparisons above. Publish units, fit IDs, validity ranges and uncertainties. Require conservation of allocated power and flow, physically plausible monotonicity and documented treatment of unsupported combinations.
3. **Automated CHT.** Run the tutorial, then a small generated debugging case. Test schema rejection, geometry scaling, region adjacency, boundary completeness, source integration, Kelvin conversion and repeatable extraction. Deliberately test failed mesh, divergence, timeout and missing fields. Require explicit rejection of all invalid runs.
4. **Numerical verification.** Start with zero heat and uniform temperature, a slab with known conduction solution, a composite interface flux test and a controlled fluid energy balance. Track residuals, temperature and pressure-drop stabilization, signed mass imbalance, interface flux mismatch and global energy balance including wall losses and transient storage. Use absolute tolerances for near-zero denominators. Compare tighter solver tolerances and at least three systematically refined meshes at representative and difficult points. Track sensor outputs, hot spots, pressure loss and outlet bulk temperature. Estimate observed order and Richardson/GCI uncertainty only when convergence supports it. Otherwise report the spread and refine. For transient runs check time-step refinement, duration and averaging. Repeat relevant checks after variant changes.
5. **Physical design studies.** Compare variants using common grids of verified accuracy, shared inputs, conservation, flow resistance, CPU ordering, temperature rise, residual patterns, computational cost and parameter sensitivity. Select within development data. Reject compensating errors such as a fitted contact resistance hiding missing fin heat removal.
6. **Calibration and experimental validation.** Predeclare tolerances in °C, flow and pressure units and numerical error budgets before scoring. Base them on intended use, sensor evidence and engineering margin. The raw README quotes ±0.5 °C IPMI, ±0.1 °C tunnel temperature, ±0.1 Pa and ±5 W energy meter. Confirm applicability to each channel and avoid treating those as independent standard deviations. Fit a small bounded parameter set with uncertainty-weighted residuals. Examine identifiability, parameter correlations and held-out bias. Freeze the accepted variant, maps and calibration before generating production labels.
7. **Synthetic release.** Approve feasible combinations, then use a seeded space-filling design with separately reserved interior, boundary and difficult-regime tests. Tag unsupported experimental regions. Run a pilot and expand based on conditioning, learning curves and validation uncertainty. Store design ID, split, three inputs, derived conditions, run IDs, variant, mesh, calibration and observation versions, T_max, component outputs, quality and uncertainty. Keep failed IDs and reasons. Audit holes and duplicates. Exclude failed, debug and incompatible runs. Never substitute rule predictions for missing CFD.
8. **Ordinary and PI-PCE.** Reuse indices, basis, derivative constraints, fit_pce and metrics in monotonic_pce.py. Add a dedicated synthetic loader. Existing inputs.load_observations requires experimental times, periods and exactly cases 1–5. Use one approved reference box and equal training budgets, splits and tuning rules. Check design rank, condition number, predictive error and constraint activity. Test slope assumptions at fixed other inputs against verified CFD and mapping uncertainty. Start with degrees 1–2. Higher degrees require interior derivative checks and a separate certification strategy. Describe this PI method as shape-constrained regression. A scalar maximum alone cannot evaluate a spatial PDE residual.
9. **Surrogate validation.** Report surrogate versus unseen CFD, CFD versus experiments and surrogate versus experiments separately. Use identical input triples for paired comparisons. Report signed bias, MAE, RMSE, worst absolute error and worst hot-side underprediction by case and support class. Include prediction parity, residual plots, calibration uncertainty and numerical uncertainty. Trace signed errors using surrogate minus experiment = surrogate minus CFD + CFD minus experiment. Do not add RMSE values.
10. **Sensitivity, forward UQ and optimization.** For independent orthonormal inputs compute mean from the constant coefficient, variance from squared nonconstant coefficients and Sobol groups by support. Cross-check by sampling. Report dependent operational scenarios separately with appropriate sensitivity measures. Propagate mapping, parameter and discrepancy uncertainty alongside input variation. At fixed P and F integrate over the specified inlet distribution for conditional risk. Define objective, temperature limit, risk tolerance, feasible actuators and margins before optimizing. Raw F cannot price fan electricity without a verified conversion. Recheck candidate optima with CFD and independent evidence before operational use.

### Prevent leakage with only five cases

Freeze outer groups before mapping or model selection. Keep each complete case and its raw time rows together. For an end-to-end grouped estimate, repeat mapping, variant choice, calibration, synthetic training and tuning inside each outer training set. Cache only simulations whose inputs and physical configuration genuinely remain identical. An alternative under a tighter compute budget is one reserved complete case with all development restricted to the others. Document whether the holdout tests extrapolation. The 19 rows have already informed historical work, so even grouped results have limited independence. Seek a new campaign for confirmatory validation. A final refit using all observations needs a separate release ID and cannot claim those same rows as independent validation.

### Review before implementation

Approve the three-input contract and sensor operator, proposed split strategy, geometry and power/flow interpretation, allowable model variants, validation budgets and intended optimization objective. Confirm dataset reuse terms before redistribution. The source README leaves licensing open. The next practical increment is a reproducible Linux baseline and a read-only auxiliary interval join with tests. Production CFD, surrogate results and control recommendations remain downstream of these decisions.
