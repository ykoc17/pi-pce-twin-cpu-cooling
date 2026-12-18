# Presentation updates

Whenever you implement new project work, run a new study, or produce new findings, update `presentation/pdf/heatwise-thermal-twin-shortened.pdf` in the same task without waiting for a reminder. Add slides at the relevant point in the deck, matching the existing style. Preserve every existing slide, its content and relative order, including all prior additions. Verify the updated PDF before finishing.

Use the latest PDF in `presentation/pdf/` as the baseline. The original shortened deck and `presentation/extend_airflow.py` alone omit subsequent additions. Avoid overwriting the cumulative deck with an earlier version.

# Current twin contract

Use configs/twin.json and configs.data_config.INPUT_COLUMNS in the order P, T_inlet, measured S (fraction). Use thermal_twin.setpoint.load_development and thermal_twin.setpoint.airflow_m3_h. Preserve Stage I selection and legacy F results. Never infer measured S from F. Keep case 4 reserved, including its raw history, and refit mappings inside development folds. Pressure is a secondary observable. See Appendix C in report/source/manuscript.txt before changing the workflow.

# Cooling control

Follow Appendix C in report/source/manuscript.txt. Workload migration is NO-GO. P and inlet are externally supplied. Only S is a routine decision. Minimize S subject to a thermal risk constraint. Keep workload fits diagnostic, command labels unknown and the 94 °C screen separate from safety limits. Do not tune against case 4 or assume authority to schedule tasks.
