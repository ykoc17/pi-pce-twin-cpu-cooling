# Choosing a configuration

Use [twin.json](twin.json) for the contract and [data_config.py](data_config.py) for columns and paths. [preprocessing_config.py](preprocessing_config.py) defines steady-window selection. Preserve the reference files and edit a [study copy](../report/thermal_digital_twin_report.pdf#page=70).

## CFD

Files below are under [cfd](cfd/). Only the three batch profiles have the schema expected by `thermal_twin.cfd_batch --config`.

| Files | Role |
| --- | --- |
| mesh.json | Section dimensions in mm, region definitions and refinement levels |
| M0.json, M1.json | Physical defaults. M0 leaves the fin zones inactive. M1 adds flow resistance and thermal exchange with nominal H of 15,000 W/(m³ K). |
| pipeline.json | Batch profile for M0 smoke runs |
| M1_development.json | Batch profile for nominal M1 on the medium mesh |
| M1_calibrated.json | Batch profile for the selected M1 on the coarse mesh, H of 6,280 W/(m³ K). The workspace verifier checks the resolved physics and solver settings against the freeze. |
| M0_numerics_v1.json | Historical verification record for M0 |
| power_split.json, auxiliary.json, physical_variants.json | Power split, auxiliary heat, airflow and contact studies. Keep for reproducing comparisons. |
| calibration.json | Development calibration controls |
| validation_v1.json and validation_v1.sha256 | Frozen M1 snapshot and checksum. Keep both immutable. |

## Experiments

| Under [experiments](experiments/) | Role |
| --- | --- |
| validation.json, workload.json | Case partition and throttling screens |
| sampling_v1.json, synthetic_schema_v1.json | Sequential design and database schema |
| standard_pce.json | Shared folds, seed, learning sizes, degree ceiling and minimum sample ratio |
| pi_pce.json | Derivative constraints and diagnostics |
| sequential_review.json | Approved training decision criteria |

Earlier raw-fan regression outputs remain in [stage 03](../results/03_legacy_experiments/) for historical comparison. The current CLI supports inspect, audit, preprocess and setpoint.
