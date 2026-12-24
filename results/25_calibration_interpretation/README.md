# Physical interpretation of calibration

changes.csv uses the direct, case-balanced RMSEs in results/14_calibration/metrics.csv and the nominal and fitted volumetric coefficients. Percentage change is 100 × (post/pre − 1), calculated before rounding. The coefficient is a model input. The other rows are errors.

socket_gap.csv extracts the ten development windows in results/14_calibration/direct.csv. The signed error equals modeled CPU2 minus CPU1 temperature difference less the corresponding measured difference. Squaring these errors, averaging within each case, averaging the four case means and taking the square root reproduces the gap RMSEs. Both the error and its increase are positive for every window. These are calibration diagnostics, with no refitting or new validation.
