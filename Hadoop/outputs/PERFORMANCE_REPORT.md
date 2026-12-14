# Hadoop Streaming Performance Report

## Execution configuration

Nine independent Hadoop Streaming jobs ran with Hadoop 3.5.0, five 32 MiB input splits, one reducer, and Python combiners. Execution used Hadoop's local MapReduce framework on one Windows host because the pre-existing HDFS/YARN services were unavailable; results are genuine MapReduce outputs, not local aggregate substitutes.

CPU and memory samples are explicitly system-wide/all-Java/Python telemetry, not exclusive container usage. Local mode does not expose YARN container CPU or memory snapshot counters; unavailable values remain null in JSON.

## Measured job performance

| Question | Seconds | Maps | Reduces | Map output records | Combine output records | Reduce input records | Shuffle bytes | Peak system CPU % | Peak Java/Python RSS MiB | Errors | Failed tasks |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q1 | 27.785 | 5 | 1 | 1233608 | 90 | 90 | 4466 | 55.0000 | 1058.9688 | 0 | 0 |
| Q2 | 40.767 | 5 | 1 | 3700824 | 215 | 215 | 6085 | 63.6000 | 1060.2383 | 0 | 0 |
| Q3 | 33.250 | 5 | 1 | 2467216 | 36551 | 36551 | 969161 | 48.0000 | 1062.1836 | 0 | 0 |
| Q4 | 23.864 | 5 | 1 | 767165 | 25 | 25 | 680 | 56.2000 | 1068.5781 | 0 | 0 |
| Q5 | 25.654 | 5 | 1 | 1233608 | 25 | 25 | 580 | 56.9000 | 1059.8008 | 0 | 0 |
| Q6 | 39.670 | 5 | 1 | 2837114 | 25 | 25 | 1340 | 58.6000 | 1060.6523 | 0 | 0 |
| Q7 | 41.020 | 5 | 1 | 2467216 | 1893 | 1893 | 58935 | 68.3000 | 1065.9375 | 0 | 0 |
| Q8 | 35.802 | 5 | 1 | 1233608 | 280 | 280 | 7203 | 93.1000 | 1067.6445 | 0 | 0 |
| Q9 | 31.879 | 5 | 1 | 739796 | 95 | 95 | 3654 | 95.0000 | 1071.2852 | 0 | 0 |

**Aggregate wall time:** 299.691 seconds. **Total reported shuffle:** 1052104 bytes.

## Bottlenecks and observations

1. Q7 was slowest at 41.020 seconds.
2. Q1–Q9 combine small fixed-width numeric aggregates. Combiners substantially reduce map output for repeated dimensions.
3. One reducer is intentional for cross-cause percentages and month-matched comparisons, but it limits reduce parallelism.
4. Local mode executes map tasks sequentially despite five logical splits. A healthy multi-node YARN deployment would enable distributed parallelism and expose container-level resource counters.
5. No failed tasks or Hadoop ERROR lines occurred in the final runs. Explicit retry counters were unavailable and are recorded as null rather than inferred.

Per-job raw logs, one-second telemetry samples, and structured metrics JSON are under `logs/q01` through `logs/q09`.
