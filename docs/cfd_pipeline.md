# Reusable OpenFOAM pipeline

This workflow automates [M0](M0.md), [M1 with effective fins](M1.md) and [M2 and M3 power sharing](power_split.md) on the [verified meshes](mesh.md). Use the repository root in Ubuntu or WSL with the editable Linux environment, Gmsh CLI and OpenCFD v2512. The commands below run the small development example.

```bash
source .venv-linux/bin/activate
source /usr/lib/openfoam/openfoam2512/etc/bashrc
python -m thermal_twin.cfd_batch
python -m thermal_twin.cfd_review
HEATWISE_CFD_SMOKE=1 python -m pytest -q tests/test_cfd_pipeline.py
```

The [batch configuration](../configs/cfd/pipeline.json) selects three development windows. The batch reads load_development only. It passes the canonical columns to the [single-job API](../src/thermal_twin/cfd.py) with the serialized [Stage I mapping](../results/setpoint/model.json). Only S is a routine control. Case 4, model calibration, surrogate training and final validation are outside this run.

## Single-job API

```python
from thermal_twin.cfd import run

# Canonical inputs, as external disturbances and fan setpoint
record = run(P_W=500, T_inlet_C=35, S_fraction=0.60, variant="M0",
             mesh_level="coarse", physical={"CPU": {"kappa": 130}},
             solver={"iterations": 1200, "write_interval": 200, "timeout_s": 3600})
if record["status"] != "success":
    raise RuntimeError(record["error"])
print(record["outputs"])

# Prescribed whole-tunnel flow bypasses the empirical map
diagnostic = run(P_W=500, T_inlet_C=35, Q_m3_h=250)
```

Both examples default to the diagnostic partition. Specify exactly one of S_fraction and Q_m3_h. Inputs are numbers in the named units. Unit labels cannot detect a wrongly scaled number that still lies inside a permitted interval.

| Input | Convention and admission limits |
|---|---|
| P_W | Total CPU power for 18 sockets, above 0 through 1,800 W. Relative energy closure requires positive power |
| T_inlet_C | 0–60 °C. Converted to kelvin for OpenFOAM |
| S_fraction | Fraction, bounded by the serialized 0.434–0.916 interval. Interior gaps are permitted interpolations with sparse support |
| Q_m3_h | Whole-tunnel flow, 1–1,000 m³/h. Direct prescription is restricted to diagnostics |

I chose the P, inlet and flow limits as broad commissioning guards for unit mistakes. They do not establish validated operating limits or equipment ratings. The M0 heat input remains P/18 for each socket. Divide by the individual checked volumes for W/m³. Apply Q/(9 × 3600 × A) with the measured mesh opening, equal parallel flow and no bypass.

## Configuration and execution

- The [model configuration](../configs/cfd/M0.json) supplies defaults. The single-job interface replaces the original observation and mesh selection. M0 remains the default. Select variant="M1" to use the [fin configuration](../configs/cfd/M1.json) with optional physical.fin overrides and staged flow and heat solves. M1 uses wmake and one process per case. Register future variants in MODELS with an explicit configuration, validation, preparation and corresponding extraction contract. Unknown names are rejected.
- [M4 through M7](physical_variants.md) extend M1 with physical.effects overrides for the selected [variant](../configs/cfd/physical_variants.json). M4 and M4b differ in auxiliary heat placement. M5 scales the representative flow, M6 adds contact resistance and M7 combines M4b and M6.
- Mesh levels are coarse, medium and fine. Physical overrides can set air, CPU and SinkBase material properties in SI units, intensity and length_over_Dh. Require positive properties, fractions in (0,1] and the common Cp convention described in M0.
- Solver settings include iterations, write_interval, timeout_s, pressure_tolerance, field_tolerance and relative_tolerance. Defaults are 1,200 iterations, write every 200, 3,600 seconds, 1e−8, 1e−11 and 0.01. Require at least 100 iterations and a final write. Every five seconds the driver records recent residuals and iteration in case/progress.json. The wall timeout applies to the solver. There is no adaptive early stopping.
- New solver jobs regenerate and check their mesh and dictionaries in isolation. The existing M0 checks read the final field files, signed opening fluxes and CPU source selections. Each successful job has a full case/history.csv and summary.json. See [the numerical checks](M0.md#numerical-checks) for the residual, stationarity, mass, energy, regional and contact limits. Numerical success makes no claim of grid independence, non-throttling validity or experimental agreement.
- By default a Python batch uses one worker. The supplied development config allows two serial OpenFOAM processes. The launcher checks Linux CPU affinity and MemAvailable, reserves 1 GiB and budgets 1, 2 or 3 GiB per coarse, medium or fine worker. Fine runs are serial. These are conservative scheduling estimates per invocation. Separate processes or schedulers need their own resource limits. A future SLURM array can assign disjoint IDs to single-worker commands on a shared filesystem supporting flock and atomic rename.

## Persistence and recovery

The run path is `runs/cfd/pipeline/<partition>/<config_hash>/<run_id>/`. The UUID identifies an attempt. The SHA-256 identity covers resolved model and solver settings, physical input and evaluated flow, CAD and mesh configuration, code fingerprints, solver version/build and mapping file hash. Direct-flow jobs carry a null mapping hash. Stage, worker count and sample name are intentionally outside simulation identity.

Run metadata are written before preparation and replaced atomically. File locks serialize identical requests. Repeating a successful request returns the same ID. A new configuration receives its own directory. If only the orchestration changes, a new attempt can reuse saved fields after matching partition, input, mapping, mesh, solver build and every file in 0, constant and system byte for byte. It copies the completed final fields and logs, records the source ID and hash and repeats extraction and quality checks. Solver time then refers to the source solve. Attempt runtime measures the current work.

Invalid input or missing prerequisites raise before launch. A failed simulation retains run.json, failure.log and available OpenFOAM logs. An interrupted attempt remains visible and a retry gets a new ID. To reconcile orphaned metadata after a worker loss use `thermal_twin.cfd.reconcile("development")` in Python. Active locks are skipped. A complete solver result can be recovered after interruption. Partial fields are retained for diagnosis and a new solve starts from iteration zero. Rerun the same batch command to rebuild missing manifest entries from the cache. Successful samples alone enter samples.csv. Keep the run tree for resume because Git ignores solver directories. The exported review is a portable evidence package.

## Cumulative designs

The [batch module](../src/thermal_twin/cfd_batch.py) expects a frozen ordered CSV with exactly this header.

```csv
sample_id,P_W,T_inlet_C,S_fraction
```

Training and test designs must have distinct IDs and input triples. Use the same dataset name for both. The registry checks exact coordinate duplicates, stable IDs, ordering and the complete submitted designs, including unselected rows. Sampling independence still depends on the upstream design. Use separate dataset names for different model or solver signatures. Never select models against the test partition.

The following are future examples. No production designs were created or executed.

```bash
python -m thermal_twin.cfd_batch --dataset study01 --partition train --design train.csv --stage 50 --ids tr001 tr004 --workers 1
python -m thermal_twin.cfd_batch --dataset study01 --partition train --design train.csv --stage 50
python -m thermal_twin.cfd_batch --dataset study01 --partition train --design train.csv --stage 75
python -m thermal_twin.cfd_batch --dataset study01 --partition test --design test.csv --stage 50
```

Allowed training prefixes are 50, 75, 100 and 150. A larger design can be supplied up front or extended at its tail. No fixed final size is required. Each invocation records the requested prefix and selected IDs. Samples retain their first successful stage and earlier successes are reused. The independent test design must contain exactly 50 rows and can also be executed in subsets. The launcher makes no sample-size decisions.

Each dataset has a design.json registry under runs/cfd/pipeline/datasets. The separate train, test or development directories hold requests, manifest.json and samples.csv. The manifest contains attempt IDs and quality flags. Full run records hold solver and mapping provenance. The CSV includes CPU powers, peaks and averages, velocity, outlet temperature, pressure drop dp_Pa, conservation metrics and explicit fixed-power and unverified throttling labels. The dataset schema is a commissioning export. Use Q_m3_h as predicted tunnel flow and dp_Pa as delta_p_CFD_Pa when converting to the [future synthetic schema](../configs/twin.json).

## Commissioning findings

We attempted four distinct development windows on the 24,232-cell coarse grid. The first low-flow point ss_0004 finished 1,200 iterations but one of the 52 outlet faces carried 9.38e−7 kg/s back into the domain. The net outflow was 0.00656145 kg/s. Even this small reversal invalidates the current strictly outward upwind audit. We retained the failed attempt and substituted ss_0013 without relaxing the check. Review outlet placement and treatment before using this workflow across the full domain. Excluding failed runs can bias coverage.

An early serialization error interrupted metadata publication for ss_0008 and ss_0012 after the solver had finished. The driver now converts NumPy quality flags to native booleans. Both earlier attempts remain recorded as interrupted. Fresh attempts verified byte-identical solver inputs, reused complete saved fields and repeated the physical and numerical checks. The manifest links them to the original solves. No temperatures were used to tune the model.

See the [comparison](../results/cfd_pipeline/comparison.csv), [accepted samples](../results/cfd_pipeline/samples.csv), [manifest](../results/cfd_pipeline/manifest.json), [design and configuration](../results/cfd_pipeline/design.json) and [unsuccessful attempts](../results/cfd_pipeline/unsuccessful_attempts.json). The export includes per-window audited summaries and compressed solver logs.

![M0 temperatures and residuals](../results/cfd_pipeline/comparison.png)

![Mass and heat balance checks](../results/cfd_pipeline/conservation.png)

The hottest result is a fixed-power, bare-base calculation. Local temperatures far exceed the range supporting the constant-air-property approximation. Active fin heat transfer and CPU response to overheating are absent. These runs exercise automation only. Neither quality flags nor test success imply physical validity.
