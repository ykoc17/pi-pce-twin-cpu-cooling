# Thermal energy balance and omitted heat sources

Run `PYTHONPATH=src .venv-linux/bin/python scripts/outlet_balance.py` from the repository root. The script reads the 19 accepted intervals, raw five-minute records, M1 air properties and archived Case 4 predictions. It runs no CFD and changes no model. See inputs.json for channel names and units in data/raw/DATA_DICTIONARY.csv.

## Measurement scope and calculation

All powers and flows cover nine servers. The inlet is the tunnel sensor before the servers. The Venturi measures total tunnel flow. The primary heat estimate follows the HEATWISE server-side temperature pairing, using the mean of the 1-wire probes behind the servers. The second estimate substitutes the server-reported outlet mean used for the Section 7.2 validation. Neither outlet mean is established as a mass-flow-weighted temperature over the tunnel cross-section. Mixing, bypass and sensor placement can affect the comparison.

For each five-minute record compute C = 1.145 × 1006 × Q / 3600 in W/K using M1 density in kg/m³, specific heat in J/(kg K) and measured volume flow Q in m³/h. Average C times the simultaneous temperature rise over each inclusive interval. CPU and full-electrical bulk rises use window-mean power divided by window-mean C. The latter assumes every watt reaches this air stream as sensible heat. It is a limiting scenario for server power alone. No tunnel fan power is added.

The raw dataset's derived temperature rise and heat were reproduced with its own heat-capacity rate. That rate is 4.70% higher than M1's at the same measured flow. The supplied values are retained in dataset_heat_W. This choice does not change the Case 4 conclusions.

## Interpretation

In all_windows.csv, air_W uses the hot-aisle probes. electrical_minus_air_W is metered demand less this estimate, not a measured loss. air_minus_cpu_W is the amount above CPU power. The estimate falls below electrical demand in 19 of 19 windows and exceeds CPU power in 17. Using the server mean as the bulk outlet instead would imply more heat than the electrical demand in all 19 windows. balance.pdf and balance.png compare both interpretations.

In case4.csv, gaps are sensor minus M1, positive for underprediction. The primary run uses mapped flow, while measured_flow uses the Venturi reading. The analytic CPU-only rise agrees with the measured-flow CFD rise to within 0.01 K. For the primary run, replacing server readings with the hot-aisle mean changes the signed outlet gaps to +5.87, +6.31, +4.78 and −0.50 K in windows 14–17. The last window gives no evidence that adding heat would improve the hot-aisle prediction.

The electrical demand above CPU power could cover the extra hot-aisle uptake in windows 14–16. It cannot alone explain the server sensor means under the bulk-flow assumption. Heat paths outside the measured stream, flow allocation and sensor weighting remain unresolved. These are experimental accounting estimates, separate from numerical energy closure in M1.
