# Data lineage

All four layers are used. Keep their identifiers intact across joins.

| Directory | Contents and use |
| --- | --- |
| [raw](raw/) | Original five-minute HEATWISE measurements, CASES.csv, DATA_DICTIONARY.csv and source notes. Treated as immutable. |
| [processed](processed/) | steady_state.csv holds the 19 selected windows. This is the reproducibility checkpoint before enrichment. |
| [derived](derived/) | Case partitions, additional measurements, mapping estimates and screening. Root CSVs retain the original fan-signal study. Use [setpoint](derived/setpoint/) for measured S and [workload](derived/workload/) for throttling diagnostics. |
| [synthetic](synthetic/M1-v1-sequential/) | train.csv and test.csv at the design root specify input locations. Only 50 of the 150 planned training positions were executed. The training outputs are in [release A](synthetic/M1-v1-sequential/releases/A/train.csv). Independent test outputs are reserved for evaluation. |

Keep measured airflow and estimated airflow separate. Case 4 and its raw history stay out of development. See [validation](../report/thermal_digital_twin_report.pdf#page=70).
