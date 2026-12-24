# Fan cooling effectiveness

Run `PYTHONPATH=src .venv-linux/bin/python scripts/fan_effectiveness.py` from the repository root. No CFD runs or fits are required. The source and release hashes are in metadata.json. The two frozen cubics agree on the plotted grid and at each actual input. The plot uses a common horizontal scale and equal vertical spans with different origins. Lines stop at the experimental endpoints of each group. Numbers identify steady windows.

## Reading the results

- windows.csv retains the 5 measured inputs, peaks, archived M1 runs, original S precision and frozen predictions. Windows 11, 12 and 19 contributed to calibration. Windows 15 and 16 came from Case 4. All five have no apparent throttling.
- curves.csv holds the cubic response at 45 °C for each reference power. In cooling.png and cooling.pdf the points use the actual operating conditions. M1 uses its archived solver setpoint, including rounding at window 19.
- reductions.csv uses positive values for cooling as S increases. The first three temperature columns use actual conditions. For the adjustment, add f(P_ref,45,S_i) − f(P_i,T_i,S_i) to each measured peak, where f is the frozen cubic. Then subtract the higher-S peak from the lower-S peak. This accounts approximately for differences up to 17 W and 0.022 °C between paired inputs, conditional on the cubic’s power and inlet sensitivities. The adjusted and raw cubic shortfalls are algebraically identical. They provide one comparison. The 12–19 contrast sums the two shorter contrasts and adds no independent evidence.

## Interpretation

From 12 to 19 the measured drop was 7.79 K versus 4.59 K for M1 and 4.66 K for the cubic. At 1,317 W the 11–15 drop was 4.45 K versus 3.00 and 2.97 K. The much smaller differences between M1 and the cubic point to a discrepancy already present in the CFD chain. With similar changes in S (12–16 and 11–15), the cubic underestimates cooling by 1.18 and 1.35 K per 0.10 increase in S. The higher-power estimate is slightly larger, but each contrast spans different cases and the lower-power 16–19 interval has a larger shortfall still. No reliable power trend follows.

A fixed effective fin coefficient could miss an increase in heat transfer with airflow. Flow distribution, differences between servers and changes in the hottest CPU are other possible contributors. The comparisons cannot identify a cause. An optimizer anchored at a lower setting could call for excessive airflow if it underestimates the cooling gained per increment. Absolute temperature bias also matters. Underprediction at a low setting could permit insufficient cooling. These observations cannot establish a safe control margin.
