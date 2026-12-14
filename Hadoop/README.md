# Flight Analytics — Python Hadoop MapReduce

## Scope and dataset

This project answers all ten analytical questions with ten independent Python Hadoop Streaming jobs. The input is `data/flights_clean_sampled_45pct.csv`: 1,233,608 data records, 22 columns, and 155,427,824 bytes. Its verified SHA-256 is `9287e270c2cc93e676df52565f08331887b45cd2f297f42e44e54543595d0f2f`.

The supplied file name indicates that sampling/cleaning happened before this project. This implementation performs **no cleaning, imputation, duplicate removal, outlier treatment, or record transformation**. Every valid-width source record is preserved. The mapper only parses values needed for aggregations. The execution runner verifies the source checksum before and after execution.

Important source characteristic: every record has `CANCELLED = 0` and `DIVERTED = 0`, and there are no missing values under the documented detector. Consequently, Q1/Q5 cancellation and diversion rates are genuinely zero and Q5 has no cancellation reasons to rank. These are computed findings, not substituted values.

## Environment used

- Hadoop 3.5.0 Streaming on Windows 10
- Java 17 and Python 3.11
- Hadoop local MapReduce framework, five logical 32 MiB input splits, one reducer per job
- `psutil` for real one-second system/process telemetry

HDFS/YARN were unavailable on the host, so the jobs use Hadoop's genuine local MapReduce implementation with `file:///` input/output. This is not a multi-node cluster and local mode executes map tasks sequentially. No results are simulated. Unavailable YARN/container metrics remain `null` in the structured logs.

## Project layout

- `src/mapper.py`: question-selective mapper; emits numeric partial aggregates.
- `src/combiner.py`: sums compatible partial aggregates per key.
- `src/reducer.py`: final distributed aggregates, correlations, rates, variability, thresholds, and matched-month comparisons.
- `src/run_jobs.py`: Hadoop Streaming execution, checksums, counter parsing, telemetry, and per-job structured logs.
- `src/resource_monitor.py`: one-second CPU, memory, process RSS, and disk-I/O samples.
- `src/export_results.py`: structured CSV export and actual-result/performance reports.
- `src/validate_results.py`: independent standard-library streaming recomputation of all ten questions; temporary SQLite verifies exact duplicates.
- `scripts/run_benchmark.sh`: complete execution entry point.
- `outputs/questions/`: analytical CSV files.
- `outputs/raw/`: unrounded reducer TSV output.
- `outputs/ANALYTICAL_RESULTS.md`: concise numerical findings for all questions.
- `outputs/PERFORMANCE_REPORT.md`: measured timings, resources, counters, and bottlenecks.
- `outputs/VALIDATION_REPORT.json`: independent validation status and numerical difference.
- `logs/q01` through `logs/q10`: raw Hadoop log, resource samples, and structured metrics for each question.

## Execute

From Git Bash:

```bash
cd "/c/Users/Omar-Elrayes/Downloads/Flight analytics project/phase3_partB_mapreduce/phase3_partB_mapreduce"
bash scripts/run_benchmark.sh
```

Optional explicit run name and Python executable:

```bash
PYTHON=python RUN_NAME=my_run bash scripts/run_benchmark.sh
```

Run selected jobs only:

```bash
python src/run_jobs.py --questions 1,6,10 --run-name selected_run
python src/export_results.py
python src/validate_results.py
```

A new run name is required for each execution because Hadoop output directories are never overwritten. Do not use an existing name unless intentionally starting a different output location. The runner uses Windows 8.3 paths solely to avoid Hadoop batch-file problems with spaces; outputs remain in this project.

For a healthy Linux/HDFS/YARN environment, adapt the filesystem/framework properties in `src/run_jobs.py` to the cluster, upload the unchanged CSV to HDFS, and replace `python` with the cluster's Python command. Do not claim YARN metrics from the supplied local-mode logs.

## MapReduce designs and definitions

### Q1 — Airline delays, cancellation rates, variability

Mapper key: airline. Values: scheduled flights, cancellations, valid arrivals, arrival-delay sum, and squared-delay sum. Reducer computes mean, cancellation percentage, and population standard deviation. Arrival metrics exclude cancelled records and records without numeric arrival delay; no replacement values are used.

### Q2 — Month, day of week, departure hour

Three dimension-tagged keys aggregate valid arrivals, delayed flights (`ARR_DELAY > 15`), and arrival-delay sum. Results are separated into month, day-name, and scheduled-hour CSVs.

### Q3 — Origins and routes

Keys are `ORIGIN|airport` and `ROUTE|origin->destination`. The reducer retains groups with at least **100 valid arrival observations** and reports scheduled count, valid-arrival count, and mean arrival delay. CSVs are sorted from highest to lowest mean delay.

### Q4 — Delay-cause contribution

For delayed arrivals only, the mapper aggregates all five recorded cause columns. Contribution is a cause's total minutes divided by the sum of all five causes. Positive-cause and recorded-cause counts are also reported. Zero-valued weather/security results are retained.

### Q5 — Cancellation reasons and yearly rates

Year keys aggregate scheduled, cancelled, and diverted records. Cancellation-reason keys count cancelled records by their unchanged source code. Empty reason output is represented by an explicit `NO_RECORDS` CSV row because there are no cancellations.

### Q6 — Distance relationship and recovery

Numeric partial sums compute Pearson correlation between distance and arrival delay. Distance buckets are `<500`, `500–1500`, and `>1500` miles. For departure delay `>0`, recovery outputs include signed mean `DEP_DELAY - ARR_DELAY`, proportion with any positive recovery, and mean positive recovery among recovered flights.

### Q7 — Taxi-out relationship and airport averages

Numeric partial sums compute taxi-out/arrival-delay Pearson correlation. Airport aggregates report mean taxi-out and associated mean arrival delay. No arbitrary airport minimum is imposed in Q7; Q3's requested 100-flight threshold applies to Q3.

### Q8 — Post-2020 versus 2019 identical months

Keys are year-month. The reducer aggregates valid arrivals, delayed flights, and delay sum, then compares each 2021–2023 month only with the same calendar month in 2019. Outputs include percentage-point and relative changes. 2020 is reported but not treated as post-2020.

### Q9 — Late departure arriving on time

Late departure means `DEP_DELAY > 0`; on-time arrival means `ARR_DELAY <= 15`. Overall and per-airline numerators, denominators, and percentages are emitted. Records without the required numeric delays are not included in the denominator.

### Q10 — Missingness, exact duplicates, and outliers

Missing tokens are blank, `NA`, `NaN`, `null`, and `none` (case-insensitive). Every one of the 22 columns appears in the missingness CSV, including zero counts.

Exact duplicate detection uses the complete parsed CSV row as a shuffle key. Duplicate excess means occurrences beyond the first; duplicate groups and excess percentages are reported. The reducer processes duplicate groups in sorted streaming order and does not retain the dataset in memory.

Outliers are counts under explicit operational rules, not silent IQR removal:

- arrival/departure delay: `< -60` or `> 180` minutes;
- taxi-out: `> 60` minutes;
- distance: `> 3000` miles.

No record is changed or excluded from any other question because of these flags.

## Performance and validation

Each `logs/qXX/metrics.json` records actual wall time, input/output bytes, logical map/reducer task counts, Hadoop counters, shuffle/spill metrics, errors, warnings, failed tasks, and monitored resource summaries. Retry count is `null` because local console counters do not expose it directly. CPU/RAM telemetry is labeled system-wide/all-Java/Python rather than falsely presented as exclusive container usage.

Validation is independent of the mapper/reducer implementation and does not use Pandas. It streams the CSV, recomputes every result family, compares all groups at relative tolerance `1e-7`, and independently verifies exact duplicate counts using temporary SQLite. The temporary database is deleted after validation. See `outputs/VALIDATION_REPORT.json` for the measured result.
