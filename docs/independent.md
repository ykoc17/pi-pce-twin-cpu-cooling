# Independent synthetic validation of M1-A-cubic-v1

**PASS for research emulation of frozen M1.** PI-PCE remains the predeclared primary surrogate. Standard PCE remains the controlled comparison. The [training review](sequential_review.md) and [freeze](surrogate_freeze.md) preceded manual test approval. Neither model changed. The identical coefficients give identical test predictions. These data establish no predictive or sample-efficiency advantage for PI-PCE.

## Independent evidence

The original 50-point optimized Latin hypercube was executed once with two workers. All 50 runs succeeded without retries. The [release](../data/synthetic/M1-v1-sequential/releases/M1-A-cubic-v1/release.json) binds the input design, run manifest, [audited CFD table](../data/synthetic/M1-v1-sequential/releases/M1-A-cubic-v1/test.csv), attempt records and compressed solver summaries to the frozen surrogate digest. The test release SHA-256 is `b3315a0ff7f34ebe574a6f1629713ad501f84a253785d115b8a176f73af8c7aa`.

The training audit was reused in the test partition. It checks M1 settings, Q(S), inlet flux, both P/18 sources, paired fin exchange, 1200 flow and 160 energy steps, native field extrema, histories and balances. Maximum absolute integrated server source error was zero at recorded precision. Maximum absolute mass and energy imbalance fractions were 4.23e−11 and 6.05e−11 or less. Maximum last-100 residual was 1.69e−8. No high-temperature runs were removed.

## Prediction accuracy

Errors are surrogate minus prescribed-power CFD maximum across the two modeled CPU solids. nRMSE divides RMSE by the observed CFD temperature range within each row. Maximum underprediction is max(0, −minimum error). Both families have the following [scores](../results/independent/M1-A-cubic-v1/scores.csv).

| Scope | n | R² | MAE K | RMSE K | nRMSE % | Bias K | Max absolute K | Under K |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Full | 50 | 0.999979 | 0.0566 | 0.0784 | 0.129 | −0.0035 | 0.3269 | 0.3269 |
| Highest power fifth | 10 | 0.999756 | 0.0981 | 0.1259 | 0.427 | −0.0304 | 0.3269 | 0.3269 |
| Warmest inlet fifth | 10 | 0.999979 | 0.0459 | 0.0614 | 0.147 | +0.0160 | 0.1430 | 0.0479 |
| Lowest setpoint fifth | 10 | 0.999941 | 0.0816 | 0.1224 | 0.252 | +0.0019 | 0.3269 | 0.3269 |

All full-test errors pass the unchanged [applicable limits](../models/M1-A-cubic-v1/criteria.json) of 0.50 K RMSE, 0.40 K MAE and 1 K each for maximum absolute error and underprediction. Rank, oversampling, conditioning and repeat variability remain training diagnostics. A single independent design cannot estimate repeat variability. See [training-only curves](../results/sequential_review/A/learning.pdf), [test parity and errors](../results/independent/M1-A-cubic-v1/parity.pdf) and [input slices](../results/independent/M1-A-cubic-v1/residuals.pdf).

The bands use the same domain fifths as the training review and overlap. Case te027 belongs to both high power and low cooling. At 1708.75 W, 28.139 °C and S = 0.43867, CFD reached 106.927 °C versus 106.600 °C predicted. The sample maximum error cannot bound future errors. The thermal boundary remains unassessed by instruction. No near-limit accuracy or safe control claim follows.

Across 29,791 grid points per derivative per model, violations beyond 1e−8 numbered zero (0%, worst magnitude zero, no locations). Minimum signed derivatives were +0.03322 K/W, +0.96626 K/K and +6.8885 K per fraction after reversing the fan sign. [Grid slices](../results/independent/M1-A-cubic-v1/derivatives.pdf) give sampled evidence only. A cubic can reverse signs between samples.

## Moment preservation

Both surrogates use independent uniform references. Empirical moments weight each design point 1/50, including for variance. Analytical mean is the constant coefficient and analytical variance is the sum of squared nonconstant coefficients.

| Moment | CFD test | PCE test | Analytical PCE | Paired change | Design change |
|---|---:|---:|---:|---:|---:|
| Mean °C | 76.35257 | 76.34909 | 76.40080 | −0.00347 | +0.05170 |
| Variance K² | 288.04467 | 287.94618 | 289.69583 | −0.09849 | +1.74965 |
| SD K | 16.97188 | 16.96898 | 17.02045 | −0.00290 | +0.05148 |

The [paired change](../results/independent/M1-A-cubic-v1/moments.pdf) subtracts CFD from PCE on identical inputs. The mean shift equals the bias and the variance shift is −0.0342%. The design change subtracts sampled PCE from analytical PCE. Together they explain the +0.04823 K and +1.65116 K² gaps between analytical PCE and sampled CFD. The larger contribution comes from finite-design integration of the surrogate. The true uniform-domain CFD moments remain unknown. This descriptive comparison has no separate approval threshold and cannot establish operational moments, tail accuracy or risk.

## Cost and reproducibility

Training used 50 runs (46.28 min), avoiding 100 relative to 150. The independent batch took 38.69 min, for 84.96 min total CFD wall time. Mean individual CFD runtime was 92.76 s under concurrent load. Warm PI-PCE and standard PCE latency was 0.961 and 0.906 ms respectively, approximately 96,500× and 102,400× faster. Vectorized 50-row times were 0.927 and 0.972 ms, about 2.50 and 2.39 million times faster than the two-worker batch. These [local measurements](../results/independent/M1-A-cubic-v1/runtime.csv) exclude surrogate loading and I/O. They use medians of nine 100-call blocks and five evenly spaced sequence positions for single-row timing. The common evaluator makes timing differences incidental.

The original execution used `python -m thermal_twin.independent` followed by `thermal_twin.independent.publish()` in Python. Publication refuses replacement. To replay from the saved test release without CFD, run the following in the project environment. Timings vary.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m thermal_twin.independent_report
python -m thermal_twin.independent_plots
python -m pytest -q tests/test_independent.py
```

These results support reference-domain research sensitivity analysis, uncertainty propagation and exploratory control studies. Physical M1 discrepancy, discretization error and unmodeled throttling remain separate. Do not select or tune using this test set. Any revision informed by these results needs fresh independent evidence.
