# Results in workflow order

The numbered folders contain the files. Relative links preserve older paths used by scripts, reports and frozen records. VS Code hides these aliases. Run `python scripts/workspace.py prepare` from the root after checkout if Git extracted links as text.

| Stage | Original study names |
| --- | --- |
| [01_audit](01_audit/) | audit |
| [02_preprocessing](02_preprocessing/) | preprocessing, preprocessing_review |
| [03_legacy_experiments](03_legacy_experiments/) | inputs, inputs_example_scenario, physics, physics_training_review, monotonic_pce |
| [04_fan_signal](04_fan_signal/) | airflow, relationships |
| [05_setpoint](05_setpoint/) | setpoint |
| [06_throttling](06_throttling/) | workload |
| [07_mesh](07_mesh/) | mesh |
| [08_M0](08_M0/) | M0 |
| [09_cfd_pipeline](09_cfd_pipeline/) | cfd_pipeline |
| [10_verification](10_verification/) | verification |
| [11_M1](11_M1/) | M1 |
| [12_power_split](12_power_split/) | power_split |
| [13_physical_variants](13_physical_variants/) | physical |
| [14_calibration](14_calibration/) | calibration |
| [15_cfd_validation](15_cfd_validation/) | validation_v1 |
| [16_sampling](16_sampling/) | sampling_v1 |
| [17_training_database](17_training_database/) | production_v1 |
| [18_standard_pce](18_standard_pce/) | pce_splits, standard_pce |
| [19_pi_pce](19_pi_pce/) | pi_pce |
| [20_training_review](20_training_review/) | sequential_review |
| [21_synthetic_validation](21_synthetic_validation/) | independent |
| [22_experimental_validation](22_experimental_validation/) | experimental_surrogates |
