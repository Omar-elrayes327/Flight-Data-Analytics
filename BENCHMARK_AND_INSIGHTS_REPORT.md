# Big Data Project — Fair Benchmarking, Performance Monitoring & Analytical Insights Report

## 1. Dataset Profile & Five Vs
- **Dataset:** US Flight Delays, Cancellations, and Performance (2019–2023)
- **Source Records (Hadoop MapReduce / Validation):** `1,233,608` records
- **Five Vs:**
  - **Volume:** Multi-million-row historical flight records (benchmarked up to `3,000,000` rows in Pandas; `1,233,608` rows in Hadoop MapReduce).
  - **Velocity:** Batch historical processing (2019–2023); no live streaming ingestion in the current pipeline.
  - **Variety:** Mixed structured types—dates (`FL_DATE`), categorical codes (`AIRLINE_CODE`, `ORIGIN`, `DEST`, `CANCELLATION_CODE`), binary flags (`CANCELLED`, `DIVERTED`), and continuous delay/distance/taxi metrics.
  - **Veracity:** Raw data contains structural nulls (e.g., `CANCELLATION_CODE` only populated for cancelled flights, delay causes only for delayed flights); validated with `0.0` maximum absolute difference across `8,661` numerical comparisons in `validate_results.py`.
  - **Value:** Actionable operational insights into airline reliability, seasonal/hourly congestion, delay propagation, and COVID-19 disruption impacts.

---

## 2. HDFS Storage Structure & Environment
- **Local Execution Note:** Hadoop Streaming jobs executed using Hadoop `3.5.0` local MapReduce framework on Windows (`4` CPU cores, `7.9 GiB` RAM, Python `3.12.10`, Pandas `2.3.3`) because pre-existing HDFS/YARN services were unavailable.
- **Input Splits:** Five `32 MiB` input splits, `1` reducer, Python combiners enabled.
- **PySpark Environment:** PySpark RDD and PySpark DataFrame/Spark SQL implementations are present in [phase_2_data_processing_eda_(2).ipynb](file:///c:/Users/Omar-Elrayes/Downloads/Flight%20analytics%20project/Flight-Data-Analytics/notebooks/phase_2_data_processing_eda_(2).ipynb); `pyspark` is not installed in the local Windows Python environment, so local PySpark execution metrics are recorded as `UNAVAILABLE_LOCAL_ENV` rather than fabricated.

---

## 3. Data Cleaning, Preprocessing & EDA
- **Notebook:** [phase_2_data_processing_eda_(2).ipynb](file:///c:/Users/Omar-Elrayes/Downloads/Flight%20analytics%20project/Flight-Data-Analytics/notebooks/phase_2_data_processing_eda_(2).ipynb) covers missing-value assessment, duplicate checks, schema/type validation, IQR-based outlier analysis, feature engineering, and 9 EDA questions (Q1–Q9).
- **MapReduce Fairness:** Hadoop MapReduce scripts (`mapper.py`, `combiner.py`, `reducer.py`) preserve raw records without imputation or outlier removal, and `validate_results.py` confirms exact numerical equivalence (`0.0` max diff across `8,661` checks) for Q1–Q9.

---

## 4. Four-Framework Performance Evaluation

### 4.1 Collected Artifacts
All structured metrics, logs, and charts are saved under [results/benchmark/](file:///c:/Users/Omar-Elrayes/Downloads/Flight%20analytics%20project/Flight-Data-Analytics/results/benchmark/):
- `benchmark_summary.csv`
- `performance_metrics_pandas_20261214_222600.csv`
- `performance_metrics_hadoop_20261214_222600.csv`
- `resource_usage_hadoop_20261214_222600.csv`
- `hadoop_counters_20261214_222600.json`
- `spark_metrics_20261214_222600.json`
- `run_manifest_20261214_222600.json`

### 4.2 Pandas Scalability (Actual Measurements)
| Rows | Median Read Time (s) | Median Compute Time (s) | Median Total Time (s) | Min Total (s) | Max Total (s) |
|---:|---:|---:|---:|---:|---:|
| 100,000 | 0.335 | 0.018 | 0.353 | 0.203 | 0.603 |
| 500,000 | 0.770 | 0.065 | 0.860 | 0.829 | 1.045 |
| 1,000,000 | 1.473 | 0.117 | 1.589 | 1.561 | 1.645 |
| 3,000,000 | 4.248 | 0.327 | 4.575 | 4.394 | 5.061 |

### 4.3 Visualizations
- ![Hadoop Execution Time Q1-Q9](results/benchmark/charts/01_hadoop_execution_time_q1_q9.png)
- ![Hadoop CPU & Memory Utilization](results/benchmark/charts/02_hadoop_cpu_memory_utilization.png)
- ![Hadoop Shuffle & Combiner Reduction](results/benchmark/charts/03_hadoop_shuffle_records.png)
- ![Pandas Scalability](results/benchmark/charts/04_pandas_scalability.png)

---

## 5. Analytical Insights & Recommendations (Evidence-Based)
1. **I/O Dominates Single-Node Pandas Execution:** Across `100K` to `3M` rows, CSV parsing accounts for **92.8%–94.9%** of total Pandas runtime (`4.248s` read vs `0.327s` compute at `3M` rows). *Recommendation:* Convert raw CSVs to columnar Parquet/Feather for repeated analytical queries.
2. **Combiners Dramatically Reduce Hadoop Shuffle:** In Q1–Q9, Python combiners collapse millions of map output records into compact fixed-width aggregates before the reduce phase, keeping shuffle volume low. *Recommendation:* Always pair associative/commutative aggregations with combiners in Hadoop Streaming.
3. **Local Mode Serializes Map Tasks:** Hadoop local mode executes the five `32 MiB` splits sequentially on one host, limiting parallelism. *Recommendation:* Deploy on a multi-node YARN cluster for true distributed map/reduce parallelism.

---

## 6. Limitations & Conclusion
- **Limitations:** PySpark (`pyspark`) is not installed in the local Windows Python environment, and HDFS/YARN daemons were unavailable; therefore, PySpark execution metrics are marked `UNAVAILABLE_LOCAL_ENV` and Hadoop metrics reflect local MapReduce mode.
- **Conclusion:** Pandas excels for single-machine in-memory workloads up to `3M` rows (`4.575s` median), while Hadoop Streaming provides deterministic, validated (`0.0` max diff across `8,661` checks) out-of-core processing with strong combiner-driven shuffle reduction.
