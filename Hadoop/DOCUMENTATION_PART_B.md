# Part B — Hadoop MapReduce Implementation and Execution

## Implementation

The final implementation uses ten independent Hadoop Streaming jobs rather than a single composite job. Each job has separate raw logs, one-second resource samples, structured counters, unrounded reducer output, and question-specific CSV results. `src/mapper.py` selects a question by its numeric command-line argument, `src/combiner.py` pre-aggregates numeric tuples, and `src/reducer.py` computes final metrics.

The source CSV is read unchanged. No data-cleaning, imputation, deduplication, outlier-removal, or general preprocessing functions are present. The mapper skips only the header and malformed-width records; the final Hadoop counters confirm 1,233,608 data records and no malformed-record custom counter. A before/after SHA-256 check protects source integrity.

Q1 uses sums and squared sums for population variability. Q2 uses dimension-tagged temporal aggregates. Q3 applies a 100-valid-arrival threshold in the reducer. Q4 calculates each cause's share of all five cause totals. Q5 computes annual rates and reason counts directly from source flags. Q6/Q7 use distributed Pearson partial sums and recovery/taxi aggregates. Q8 compares 2021–2023 only with identical 2019 months. Q9 reports late-departure/on-time-arrival counts and rates. Q10 shuffles complete rows for exact duplicate counts and explicitly reports all missingness/outlier categories without modifying observations.

## Execution and measured artifacts

Hadoop 3.5.0 Streaming executed with five 32 MiB logical input splits and one reducer. The host's pre-existing HDFS/YARN services were unavailable, so execution used Hadoop's local MapReduce framework. This limitation is stated in every metrics file and in the performance report; no distributed-cluster or container-level measurements are invented.

The complete final workload comprised Q1–Q9 in run `full_20261214` and the expanded all-zero-category Q10 in `q10_complete_20261214`. Q10 was rerun so all 22 missingness columns and all four outlier rules appear even when their counts are zero. Current `logs/q01` through `logs/q10` and `outputs/raw` correspond to these final successful jobs.

See:

- `outputs/ANALYTICAL_RESULTS.md` for actual answers and numerical findings.
- `outputs/PERFORMANCE_REPORT.md` for per-job timings, task counts, shuffle metrics, resource telemetry, and bottlenecks.
- `outputs/VALIDATION_REPORT.json` for independent all-question validation.
- `README.md` for execution instructions, exact definitions, limitations, and artifact descriptions.

The supplied source itself contains zero cancellations, zero diversions, and zero missing values. These findings are retained and prominently documented rather than “corrected.” Exact duplicates and rule-based outliers are counted but never removed.
