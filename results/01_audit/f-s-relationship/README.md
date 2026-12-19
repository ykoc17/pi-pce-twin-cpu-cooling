# Does the switch from F to S change the experimental picture?

**Suggested Chapter 2 figure** — [Vector PDF](fan_signals.pdf) or [400 dpi PNG](fan_signals.png).

**Caption** — Raw tunnel fan signal F and measured actuator setpoint S in development cases 1, 2, 3 and 5. (A) Gray dots show 999 paired five-minute readings. Colored symbols show the 15 steady-window means. (B) Windows are ordered by mean F. Each signal is scaled from its own minimum to maximum. Both increase in exactly the same order, but the distances between operating points differ. Lines guide the eye across windows and do not represent measurements in the gaps.

## Suggested text

The original steady-state selection used the raw fan signal F. We retained its time intervals and averaged the measured fan setpoint S over the same samples. Across 15 development windows, F and S ranked the operating points identically (Spearman ρ = 1.000). Both show sparse coverage, a strong pooled association with inlet temperature and a weak pooled association with total CPU power. The numerical ranges, Pearson correlations and spacing of operating points change with the signal. Values reported for F therefore remain specific to F.

## Evidence and limits

- The air dataset dictionary identifies tunnel_fan_power_raw as F with unverified units and tunnel_fan_setpoint_fraction as S on a 0–1 scale. Neither was estimated from the other. The four development cases supply all 999 finite pairs. Case 4 and unlabeled transitions are excluded.
- For the original 15 development windows, the script checks IDs, periods, cases, inclusive endpoints, counts, CPU power, inlet temperature and F against the processed selection. It verifies all 329 distinct five-minute timestamps and recomputes both signal means from raw measurements. The largest discrepancy from stored means is below 5 × 10⁻¹³. This checks retention of the original windows. Reselecting windows with S could give different results.
- Pooled five-minute Pearson r = 0.982 and Spearman ρ = 0.993. [Within-case plots](within_cases.pdf) use separate axes to show local scatter. Within-case ρ ranges from 0.673 to 0.970. Case separation contributes to the pooled association. The timestamps are serially related, so no independent-sample significance test is claimed.
- [Input projections](input_coverage.pdf) use one point per steady window. Markers can overlap near repeated inlet settings. The pooled power association hides within-case trends. With only two windows in Case 5, its window-level correlation is omitted.

| Steady-window statistic | F | S |
| --- | ---: | ---: |
| Range | 0.12164–0.73057 | 0.43509–0.90214 |
| Pearson r with power | 0.188 | 0.135 |
| Pearson r with inlet temperature | 0.789 | 0.886 |
| Spearman ρ with power | −0.029 | −0.029 |
| Spearman ρ with inlet temperature | 0.847 | 0.847 |
| Convex hull as share of bounding box | 22.72% | 17.38% |

The steady-window F–S Pearson correlation is 0.979. For each of (P, inlet, F) and (P, inlet, S), scale all three coordinates independently to [0, 1] using development-window extrema. The volume of their three-dimensional convex hull then equals the fraction of that box enclosed by the observed points. The hull bridges unsampled gaps. It does not measure operating probability or certify interpolation accuracy. These percentages apply only to the 15 development observations. They cannot establish numerical equivalence for all 19 historical observations.

## Reproduction

From the repository root with the Linux environment active, run `python scripts/fan_signal_audit.py`. The outputs include three PDF/PNG figure pairs, association.csv, the two full correlation matrices, coverage.json and window_check.csv. Each five-minute pair receives equal weight for raw summaries and each window receives equal weight for steady summaries.
