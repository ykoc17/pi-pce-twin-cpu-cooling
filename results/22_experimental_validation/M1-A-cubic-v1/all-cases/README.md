# Supplementary agreement across Cases 1–5

Run `PYTHONPATH=src .venv-linux/bin/python scripts/all_cases.py` from the repository root. Existing results are checked against the frozen model and reused. Missing flagged development records require the project OpenFOAM environment.

In metrics.csv, normal means no apparent throttling, all includes every steady window, and throttling pools suspected and strong evidence. Each window contributes one squared temperature error. RMSE is the square root of their arithmetic mean in K. M1 and cubic errors use the highest of the 18 measured window-mean CPU temperatures as reference. The last column isolates approximation error against M1. Both frozen cubics produce identical predictions.

The ten clear development runs come from results/14_calibration/runs at H = 6280 W/(m³ K). The five flagged development runs are stored here in runs/. The four Case 4 predictions come from the frozen primary experimental comparison using predicted airflow. Only Case 4 was independently held out. The pooled metrics include calibration observations. Flagged windows test prescribed-power thermal predictions without modeling throttle feedback.

In windows.csv, S_fraction is the surrogate input. The original development intervals are averaged again to recover full precision because the released 12-decimal value for ss_0019 (0.902142857143) exceeds the frozen upper bound by about 1.43e-13. The original mean exactly matches that bound (0.9021428571428572). CFD_S_fraction preserves the released solver inputs and Q_m3_h their mapped airflow. Case 4 retains its archived inputs. No clipping, extrapolation or refitting is used.
