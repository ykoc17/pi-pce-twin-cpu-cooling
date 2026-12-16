# Stage A synthetic training release · M1 v1

The approved [sequential design](sampling_v1.md) and [frozen calibrated simulator](validation_v1.md) define this release. The authorization covers exactly the first 50 training points. The existing ten pilot runs count toward the 50. Each label is a prescribed-power response. Total CPU power and inlet temperature are supplied externally, while S is the sole routine control.

## Contents

- [Training database](../data/synthetic/M1-v1-sequential/releases/A/train.csv) with 1-based original sequence indices, sample and run IDs, physical inputs, CPU and flow outputs, quality and domain flags, runtime and configuration fingerprints.
- [Ordered inputs](../data/synthetic/M1-v1-sequential/releases/A/inputs.csv) and [schema](../data/synthetic/M1-v1-sequential/releases/A/synthetic_schema_v1.json). CPU power is the total across all 18 CPUs. Q is total tunnel airflow. CPU temperatures are representative-solid peaks or volume averages as named. T_max_C is the hotter of the two peaks.
- [Release index](../data/synthetic/M1-v1-sequential/releases/A/release.json) with digests, frozen model snapshot, design freeze, original run IDs and [compressed records](../data/synthetic/M1-v1-sequential/releases/A/records.json.gz) containing actual job inputs, outputs, quality checks, native solver summaries and log digests. [Batch records](../data/synthetic/M1-v1-sequential/releases/A/batches.json) preserve submitted and reused IDs. [Failed attempts](../data/synthetic/M1-v1-sequential/releases/A/failed_attempts.json) are separate from accepted labels.
- [Stage statistics](../results/production_v1/A/summary.json), [ranges](../results/production_v1/A/ranges.csv), [design coverage](../results/production_v1/A/coverage.json), [thermal response](../results/production_v1/A/response.pdf), [cooling and pressure](../results/production_v1/A/cooling.pdf) and [conservation and runtime](../results/production_v1/A/quality.pdf).

## Execution and quality checks

Before submission the runner checks the signed-off design file digests, model snapshot, registry, exact input triples, full solver job identities and original pilot run IDs. It requests only missing or explicitly retried training IDs. The existing two-worker scheduler uses isolated directories, per-job locking and persistent outcomes. Job-level flow reuse requires identical rendered flow dictionaries and solver version. The fallback OpenFOAM default is never used. The pinned settings are OpenCFD v2512, coarse mesh, 1,200 SST flow steps and 160 coupled energy steps. H remains 6,280 W/(m³ K). The pipeline allows 3,600 seconds per solver invocation, kills the process on timeout and retains the attempt and error. The resource log samples system load, Linux available memory, free disk and published counts every 15 seconds. The final batch record is authoritative because a periodic sample can precede the last completion.

[Publication](../src/thermal_twin/production_release.py) requires a complete prefix. It verifies all rows, including pilots, against the frozen job and renderer. It re-reads both CPU source dictionaries, cell selections and volumes, cell temperature fields, peak histories, inlet and outlet fluxes, pressure and energy terms. It checks P/18 per CPU, Q(S)/9 per server, inlet velocity from actual mesh area, Celsius conversion and the larger peak. Airflow must enter and leave through the designated patches with no backflow. Fin base and air exchange must cancel. Positive pressure loss, positive mass rates, heated air, physically ordered solid temperatures and finite outputs are required. No upper CPU temperature cutoff enters these checks.

The original gates require mass and energy imbalance fractions below 10⁻⁵ and 10⁻³, respectively. They include maximum residual below 10⁻⁵, final 100-step temperature spans below 0.01 K, region imbalance below 0.02 W, interface error below 0.01 W, ideal-contact jump below 0.01 K, outlet drift below 0.01 K and pressure drift below 0.1% of passage drop. Successful solver exit alone is insufficient. Residuals and conservation assess numerical consistency, not experimental accuracy.

Eligibility is numerical validity at the prescribed power. The engineering limit is unset. Both demo_limit_C and thermal_limit_exceeded are therefore null, including on hot rows. Null never means safe. Given an external limit, an analysis copy may flag T_max_C above it without discarding the label. The model omits throttling and recovery, individual hardware dispersion and non-CPU heat. High predicted temperatures can represent states that real CPUs would not sustain.

## Reproduction and later additions

Use the repository root, pinned Linux Python environment and OpenCFD v2512. The Stage A commands are

```bash
python -m thermal_twin.production A
python -m thermal_twin.production_release A
python -m thermal_twin.production_report A
python -m pytest -q tests/test_production.py
```

The first command requires the local pilot cache, registered design and native run directories. The second publishes an immutable release through a temporary directory after validation. The third rebuilds the plots and machine-readable report. The release includes portable solver summaries and input evidence. Retain the local run tree for field-level replay, execution and future extensions.

For manual review of unsuccessful jobs, inspect the dataset manifest in `runs/cfd/pipeline/datasets/M1-v1-sequential/train/`, the execution records in its sibling `execution/` and each `runs/cfd/pipeline/train/<config_hash>/<run_id>/`. Check run.json, failure.log, the flow link, solver logs, progress and host resources before retrying. Distinguish an operational interruption from divergence or invalid balances. Resume the same approved stage only after review. Accepted samples are skipped. Never interpolate, remove or replace a failed coordinate. A changed physical or numerical specification requires a new version and a consistent verification plan.

The [extension interface](../src/thermal_twin/production.py) takes one explicit stage letter. The sequence is A → B (+25) → C (+25) → D (+50). Each later call requires the preceding published stage. The release builder enforces unique IDs, contiguous indices and exact equality of every earlier row. Each cumulative release has its own directory. The training database can stop at any approved prefix. No automatic extension or test execution is part of this interface.

## Stage A findings

The audit accepted **50 of 50 planned labels**. Ten matched the originals across every pilot column. The approved 40 additional jobs all finished without failures, retries or timeouts. Zero numerical rejections and 50 unknown thermal-limit flags were recorded. The repeated submission check found all 50 verified and requested zero jobs. No model, design, solver or mapping changes were needed. No extensions, independent test jobs or surrogate fits were run.

| Timing and storage | Result |
|---|---:|
| Two-worker production batch | 2,226.97 s (37.12 min) |
| Previously completed pilot batch | 549.58 s (9.16 min) |
| Sum of elapsed batch times | 2,776.55 s (46.28 min) |
| Mean / maximum new job | 111.21 / 127.29 s |
| Mean / maximum job across all 50 | 110.92 / 148.79 s |
| Minimum available memory sampled during production | 6,686 MiB |
| Minimum free disk sampled | 198.57 GiB |
| Portable release including summary records | 154,025 bytes (150.4 KiB) |
| Local energy cases and shared flow solutions | 2.30 GiB |

Individual job times overlap. Batch time excludes the interval between studies, preflight, publication and plotting. Cache storage sums logical file bytes of the 50 accepted job directories and distinct associated flow directories, excluding unrelated registry overhead. Filesystem allocation can differ. The portable copy cannot replace the cache for full native-field inspection.

| Numerical diagnostic | Largest absolute value |
|---|---:|
| Integrated power minus P/9 | 0 W at stored precision |
| Last 100 active residuals | 1.69 × 10⁻⁸ |
| Final temperature span | 1.03 × 10⁻¹² K or less |
| Mass imbalance fraction | 2.82 × 10⁻¹¹ or less |
| Energy imbalance fraction | 6.07 × 10⁻¹¹ or less |
| Regional imbalance | 5.08 × 10⁻⁹ W or less |
| Interface heat mismatch | 1.77 × 10⁻¹¹ W or less |

### Coverage and thermal interpretation

The exact prefix covers 387.87–1,777.94 W, 25.28–44.97 °C and S = 0.43906–0.89463. Each coordinate occupies 50 of 50 strata. There are no duplicate points. The PT, PS and TS projections occupy 25, 25 and 24 cells respectively of a 5 × 5 grid. Centered discrepancy is 0.000631 and minimum distance in the unit cube is 0.1813. Five inputs lie within the development convex hull, three within the screened calibration hull and 23 within the measured fan bands. These counts describe different aspects of support and must not be added.

Mapped tunnel airflow ranges from 171.97 to 366.55 m³/h, inlet speed from 0.804 to 1.713 m/s and passage pressure drop from 3.25 to 8.61 Pa. CPU2 was hotter in every modeled passage. Peak temperatures span 42.81 °C (tr003) to 110.13 °C (tr001). The greatest rise above inlet was 72.78 K (tr028). No engineering threshold was configured, so there is no exceedance count. For each position, the temperature rise divided by its applied socket watts decreased in order of increasing S across these 50 points. This is consistent with the fixed-property model. Inputs vary jointly, so these scatter plots cannot establish global partial derivative signs.

Numerical acceptance does not narrow the [experimental limitations](validation_v1.md). In particular, representative solid temperatures differ from the maximum across 18 sensors. The earlier calibrated coarse-to-medium changes at two development points are not an error bound on this box. The extra digits in the CSV preserve solver provenance. No inference about surrogate adequacy, required final sample count or safe deployment follows from this release.
