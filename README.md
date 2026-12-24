# Physics-Informed PCE for a Thermal Digital Twin of a Data Center

This project predicts steady peak CPU temperature in °C from total CPU power across 18 CPUs (W), tunnel inlet temperature (°C) and the fan actuator setpoint (fraction). Only the setpoint is a routine control. The model accepts prescribed power and does not simulate throttling feedback or certify a thermal safety margin.

Check the [final Word report](report/thermal_digital_twin_report.docx) and its [PDF](report/thermal_digital_twin_report.pdf). All commands below run in Bash at the repository root. Start with a **complete Linux checkout**, including data, configuration, geometry, models and numbered results. Neither a populated runs directory nor the author's virtual environment is needed.

## How to reproduce the results?

On Ubuntu 24.04 or Ubuntu under WSL2, use the Linux filesystem, e.g. a checkout under your home directory. Use Python 3.12 and install its venv support if necessary.

```bash
sudo apt install python3.12 python3.12-venv
```

**One command to repeat the analysis from raw measurements using the submitted CFD checkpoints**, without installing OpenFOAM, is

```bash
bash reproduce.sh replay
```

This is the recommended first check. Allow about seven minutes after installation on the tested machine. It reconstructs the experimental windows and mappings, repeats the calibration using stored CFD responses, checks Case 4 evidence, regenerates the sampling design, refits both surrogates, repeats model selection and validation, and rebuilds the supplementary analyses. It reuses the archived mesh and CFD records, synthetic targets and original run costs. It cannot verify the solver itself. See the next section for a fresh solver run.

**One command for the full rebuild from raw data, including new OpenFOAM simulations**, after installing the solver prerequisites below, is

```bash
bash reproduce.sh full
```

This needs Python 3.12 as well as OpenFOAM v2512 installed.

On first use the launcher creates a local `.venv-linux` if missing, installs [locked Python dependencies](requirements-linux-lock.txt) and the project package, and prepares relative result links. Internet access to the Python package index or an equivalent local wheel source is needed for installation. Set `TWIN_VENV` to an absolute path for a different dedicated environment. The launcher limits numerical library threads to one per process.

### What counts as a pass?

Look for **PASS replay** or **PASS full** with **38 comparisons** followed by **PASS check** and exit code 0. The comparison record, stage timings and regenerated results are under `runs/studies/replay/` or `runs/studies/full/`. Open `comparison.json` for the checks, `reproduction.json` for progress, and the numbered folders under `results/` for evidence. The checked-in files below are the reference, separate from both runs.

| Report result | Expected result | Reference file |
| --- | --- | --- |
| Steady data and screening | 19 windows, 15 development and 4 Case 4. Across all cases 13 clear, 3 suspected, 3 strong | [Windows](results/29_throttling_grids/windows.csv) |
| Mesh | 24,232 / 96,928 / 387,712 cells, inlet 0.006604 m² | [Mesh checks](results/07_mesh/summary.json) |
| M1 calibration | H ≈ 6,283.37, selected 6,280 W/(m³ K). Position RMSE 12.76 → 2.78 K | [Fit](results/14_calibration/optimizer.json), [errors](results/14_calibration/metrics.csv) |
| Case 4, M1 | 1.198 K RMSE for 3 clear windows, 5.504 K for all 4 | [Physical validation](results/15_cfd_validation/metrics.csv) |
| Sampling and model selection | 50 training runs. STOP at degree 3, 20 coefficients, repeated CV RMSE 0.160 K for both models | [Candidates](results/20_training_review/A/candidates.csv) |
| Independent synthetic validation | 50 test runs. RMSE 0.0784 K for both cubics | [Errors](results/21_synthetic_validation/M1-A-cubic-v1/scores.csv), [moments](results/21_synthetic_validation/M1-A-cubic-v1/moments.csv) |
| Case 4, cubic | 1.182 K clear, 5.444 K all | [End-to-end errors](results/22_experimental_validation/M1-A-cubic-v1/metrics.csv) |
| Supplementary pooled agreement | M1 / cubic RMSE 3.104 / 3.126 K clear, 5.211 / 5.197 K all. Includes calibration cases | [All cases](results/22_experimental_validation/M1-A-cubic-v1/all-cases/metrics.csv) |

The two cubics agree because ordinary least squares already satisfies the sampled constraints. The primary surrogate is PI-PCE. Case 4 is the single reserved experimental case. A small synthetic RMSE measures agreement with CFD and does not imply the same accuracy against real sensors.

## Full solver prerequisites and runtime

The reference machine used Ubuntu 24.04 x86-64, Gmsh 4.12.1 and **OpenCFD OpenFOAM v2512**, package 2512.0-2, build `_bd2b6720-20260127`, double precision, 32-bit labels. Use an ordinary user account. Install the OpenCFD package repository for Ubuntu if it is not already configured. The following packages include development headers, the dynamic code compiler and GNU time.

```bash
sudo apt install openfoam2512-default gmsh build-essential time
source /usr/lib/openfoam/openfoam2512/etc/bashrc
chtMultiRegionSimpleFoam -help
```

If installed elsewhere, export `FOAM_BASHRC` with the full path to its bashrc. The full command checks the solver build against the reference before launching expensive jobs. It uses blockMesh, splitMeshRegions, topoSet, checkMesh and wmake. The supplied geometry exports suffice without FreeCAD. Use a short path without spaces and a filesystem permitting symlinks and execution of compiled code.

The [verified full rebuild](results/30_reproducibility/full.json) took **6 h 29 min** and used about **15 GB**. Reserve at least 25 GB of free disk. All 38 comparisons passed. At stored precision, all 100 newly simulated peak temperatures, outlet temperatures and pressure drops matched the submitted values exactly, as did all 20 coefficients of each surrogate. The rebuild spent four hours on numerical verification, 40 minutes on training simulations and 41 minutes on the independent test stage. Wall time varies considerably. Most production batches request two workers with memory checks. The benchmarking study also tries four when memory permits. No 75-, 100- or 150-run training extensions are launched. Avoid running multiple solver studies concurrently on a laptop.

## Checkpoints

The same stage names work in both modes. These examples use the full run. Replace `full` with `replay` for the checkpoint-based analysis. Use a new name to preserve an earlier run, e.g. `bash reproduce.sh replay --name second`. Include the same name when resuming.

```bash
# Begin a new study and stop after preprocessing
bash reproduce.sh full --until raw

# Continue from the first unfinished stage
bash reproduce.sh full --resume

# Or restart at a completed boundary and continue to the end
bash reproduce.sh full --from mesh
bash reproduce.sh full --from numerics
bash reproduce.sh full --from physics
bash reproduce.sh full --from calibration
bash reproduce.sh full --from case4
bash reproduce.sh full --from design
bash reproduce.sh full --from training
bash reproduce.sh full --from fit
bash reproduce.sh full --from test
bash reproduce.sh full --from analysis
bash reproduce.sh full --from check
```

These are alternatives. A new run refuses to overwrite an existing study. `--from` requires all preceding stages to have succeeded in that study. `--until` is inclusive, e.g. `bash reproduce.sh replay --from fit --until fit` reruns just the training-only comparison. A completed study can be checked again with `--from check`.

| Stage | What runs |
| --- | --- |
| raw | Audit, steady selection, independent interval checks, original fan-signal studies, setpoint mapping and throttling screen |
| mesh | Geometry and three mesh levels |
| numerics | M0, commissioning, grid and solver sensitivity, perturbations and benchmarks |
| physics | Effective fins, power distribution and physical variants |
| calibration | Bounded fit, grouped diagnostics and direct checks |
| case4 | Frozen physical validation with mapped and measured flow |
| design | Regenerate nested training inputs and separate test inputs |
| training | Ten pilots plus 40 new runs in the full mode, or the archived training release |
| fit | Shared splits, PCE, PI-PCE, learning curves, STOP decision and freeze |
| test | Independent CFD test, moment checks and experimental prediction errors |
| analysis | All-case comparison and results 23–29 |
| check | Compare the regenerated data with the published reference |

Failures return a nonzero exit status. An interrupted or failed rerun may have an absent or INCOMPLETE comparison record. Only a fresh PASS counts. Inspect the last printed command and the study's solver logs under `runs/cfd/`. Resume after correcting an environment problem. Cached successful jobs may be reused. Interrupted native verification cases may require a new named study. Changing code, physical settings or inputs requires a new study. Historical exploratory experiments in results/03 and manual Word editing are outside the final scientific workflow.

## Tests and verification details

```bash
bash reproduce.sh tests
bash reproduce.sh smoke
```

The first command runs the automated test suite. In a clean checkout with solver tools available, expect 233 passed and two skipped. The second command runs those two skipped tests. Live CFD tests are opt-in and some geometry checks depend on installed tools. These cover real M1 fin exchange and the M0 pipeline. The smoke command needs the full solver environment. The smoke tests use temporary storage and the local pipeline cache.

The workflow checks signed-off release hashes, window IDs and timestamps, input designs, numerical quality, fit diagnostics, coefficients, errors, moments and supplementary results. Fresh timings, solver logs, run IDs and rendering metadata vary. The [comparison script](scripts/reproduce_checks.py) uses absolute tolerances, generally 0.0001 for CFD quantities and 0.00001 for fitted coefficients, with tighter checks on design coordinates. A full rebuild records its own manifest digests before test execution. It does not replace the submitted freeze. The original run manifests remain in the release for comparison.

## Use the frozen twin

After environment setup, from the repository root run

```bash
PYTHONPATH=src .venv-linux/bin/python - <<'PY'
from thermal_twin.surrogate_freeze import load_frozen
print(load_frozen().predict([[1000, 35, 0.65]]))  # W, °C, fraction
PY
```

See [data](data/README.md), [configuration](configs/README.md), [geometry](geometry/), [Python implementation](src/thermal_twin/), [local solver storage](runs/README.md), [numbered results](results/README.md) and [frozen models](models/README.md). The [supplementary studies](results/23_fan_cooling_effectiveness/) cover fan response, [outlet heat](results/24_outlet_temp_discrepancy/), [calibration](results/25_calibration_interpretation/), [cubic structure](results/26_cubic_structure/), [coverage](results/27_input_coverage/), [reference sensitivity](results/28_reference_sensitivity/) and [throttling labels](results/29_throttling_grids/).
