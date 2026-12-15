# Linux setup and experimental workflow

Run from the checkout root in Ubuntu or VS Code Remote WSL. Tested on Ubuntu 24.04 x86-64 with CPython 3.12.3. Use a Linux filesystem and install Python 3.12 with venv support. Select `.venv-linux/bin/python` in VS Code. Existing Windows environments and requirements-lock.txt can remain in place.

```bash
python3.12 -m venv .venv-linux
source .venv-linux/bin/activate
python -m pip install -r requirements-linux-lock.txt -e '.[dev]'
python -m pip check
thermal-twin setpoint
python -m pytest -q
```

[pyproject.toml](../pyproject.toml) declares dependency ranges and the build backend. The [Linux lock](../requirements-linux-lock.txt) pins the tested runtime and test dependencies. The editable install uses pip build isolation. No OpenFOAM or CAD installation is needed for these steps.

The [canonical release](setpoint.md) reads frozen intervals and writes separate tables under data/derived/setpoint and analyses under results/setpoint. Use `thermal_twin.setpoint.load_development()` for new research.

## Historical Stage I reproduction

The [experimental module](../src/thermal_twin/experimental.py) loads raw measurements, checks the dictionary, and runs the existing selector in memory. It compares every exported field with the frozen CSV at the original 12 significant digits, allowing platform newline differences. It then independently joins samples by inclusive timestamps and verifies case, cadence, sample count, input and sensor means, target and electrical totals. Missing or nonfinite required channels in accepted intervals stop the export. Missing data elsewhere remain untouched.

Only the three named CSVs under data/derived are regenerated. The legacy preprocess command writes historical output locations by default. Use the module above to reproduce the experiment without replacing those files.

| Location | Ownership and use |
|---|---|
| data/raw, data/processed/steady_state.csv | Original air measurements and frozen experimental baseline. Read only. |
| data/derived | [Development](../data/derived/development.csv), [reserved measurements](../data/derived/held_out.csv) and [input coverage](../data/derived/held_out_coverage.csv). Keep separate. |
| geometry | Existing STEP, FCStd, macro and geometry notes. Keep the original paths. |
| cfd/templates/v2512, configs/cfd | Reserved for OpenCFD templates and physical study settings. Empty in this phase. |
| runs/cfd, data/synthetic | Ignored local solver runs and future versioned synthetic releases respectively. |
| configs/experiments, configs/*.py | Case assignment and existing schema and selection settings. |
| src/thermal_twin, scripts, tests | Reusable modules, existing wrappers and regression suite. |
| results, docs | Existing evidence and future per-study results, plus the [validation protocol](validation.md) and [decision register](decisions.md). |

## Historical F measurement contract

The twin maps **(P, T_inlet, F) → T_max**. The coordinates can be specified independently. Observed settings are correlated. Only the three columns in `configs.data_config.INPUT_COLUMNS` enter the public model. Never select all numeric columns as features.

| Field | Unit | Meaning within each accepted interval |
|---|---|---|
| total_cpu_power_W | W | P, mean of reported total across 18 CPUs. Checked against all individual powers at each selected time. |
| server_inlet_air_temp_tunnel_C | °C | T_inlet, mean upstream tunnel sensor reading. |
| tunnel_fan_power_raw | unverified | F, original signal averaged without rescaling. No W, kW or RPM assumption. |
| equilibrium_max_cpu_temp_C | °C | T_max, largest of 18 individual CPU interval means. hottest_cpu records its identity. |
| mean_instantaneous_cpu_max_C | °C | Diagnostic mean of row maxima. This can mix different sensors. |
| cpu_temp_C__srvN_cpuM | °C | Individual interval mean, server N = 1…9, CPU M = 1…2. Existing SD and slope fields use °C and °C/min. |
| cpu_power_W__srvN_cpuM | W | Mean individual reported CPU power with the same indices. |
| total_server_power_W | W | Energy meter reading averaged across time for the nine servers together, including CPU demand. |
| auxiliary_electrical_power_W | W | Mean of total_server_power_W minus total_cpu_power_W at matching times. Includes other loads, conversion losses and measurement discrepancies. No direct component measurement or heat allocation is implied. |
| tunnel_airflow_m3_h, tunnel_airflow_m3_s | m³/h, m³/s | Mean venturi reading and its conversion by division by 3600. No per-server split. |

Keep case_id, operating_period_id, observation_id, start_time, end_time, duration_minutes and sample_count. Times are source-local with unknown timezone. Duration is end minus start. IDs are assigned on the original sequence before partitioning. The 421 retained samples give 19 observations from 25 candidate periods. All required channels are present in those windows, including both server 8 power channels despite gaps elsewhere.

The primary evidence is the [dictionary](../data/raw/DATA_DICTIONARY.csv), [curation notes](../data/raw/README.md) and supplied [Ahmadi et al. paper](../paper.pdf), DOI 10.1016/j.csite.2026.107650, especially §§2.7–2.8 and Fig. 9. The paper distinguishes energy-meter and CPU power and describes IPMI sensor uncertainty and time averaging. The maximum over 18 interval means and the 30-minute selection rule are project definitions. The meter uncertainty should not be assigned directly to each CPU or the residual.

See the [empirical airflow mapping](airflow.md) for the development fit, limitations and presentation update.

See the [fan control, CPU allocation and auxiliary power study](relationships.md) for development-only comparisons and open CFD decisions.

## Cooling-control revision

See the [workload study](workload.md) and [cooling schema](../configs/twin.json). Reproduce with `python -m thermal_twin.workload`. Keep measured or forecast P external. The only routine control is S.
