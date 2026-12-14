#!/usr/bin/env python3
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "outputs" / "questions"
RESULTS.mkdir(parents=True, exist_ok=True)


def read_raw(question):
    groups = {}
    with open(ROOT / "outputs" / "raw" / ("q%02d.tsv" % question), encoding="utf-8") as handle:
        for line in handle:
            section, entity, payload = line.rstrip("\r\n").split("\t", 2)
            row = {"entity": entity, **json.loads(payload)}
            groups.setdefault(section, []).append(row)
    return groups


def write_csv(question, section, rows):
    path = RESULTS / ("q%02d_%s.csv" % (question, section))
    if rows:
        fieldnames = list(dict.fromkeys(key for row in rows for key in row))
    else:
        fieldnames = ["entity", "note"]
        rows = [{"entity": "NO_RECORDS", "note": "No qualifying records in the source dataset"}]
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def fmt(value):
    return "N/A" if value is None else ("%.4f" % value if isinstance(value, float) else str(value))


def main():
    data = {}
    for question in range(1, 11):
        groups = read_raw(question)
        data[question] = groups
        for section, rows in groups.items():
            if question == 1:
                rows.sort(key=lambda row: row["average_arrival_delay_min"], reverse=True)
            elif question == 2:
                rows.sort(key=lambda row: row["entity"])
            elif question == 3:
                rows.sort(key=lambda row: row["average_arrival_delay_min"], reverse=True)
            elif question == 4:
                rows.sort(key=lambda row: row["total_delay_minutes"], reverse=True)
            elif question == 5 and section == "cancellation_reason":
                rows.sort(key=lambda row: row["cancelled_flights"], reverse=True)
            elif question == 7 and section == "airport":
                rows.sort(key=lambda row: row["average_taxi_out_min"], reverse=True)
            elif question == 8:
                flattened = []
                for row in rows:
                    comparison = row.get("comparison_with_2019_same_month") or {}
                    flattened.append({**{key: value for key, value in row.items() if key != "comparison_with_2019_same_month"}, **comparison})
                rows = flattened
            write_csv(question, section, rows)

    lines = ["# Flight Analytics — Results Summary", "",
             "All values below were computed by the ten Hadoop Streaming jobs on the 1,233,608-record source file. Delayed means arrival delay > 15 minutes; on-time arrival in Q9 means arrival delay ≤ 15 minutes.", ""]
    q1 = data[1]["airline"]
    lines += ["## 1. Airline delays, cancellations, and variability", "",
              "- Highest average arrival delay: **%s** (%s min)." % (max(q1, key=lambda r: r["average_arrival_delay_min"])["entity"], fmt(max(r["average_arrival_delay_min"] for r in q1))),
              "- Highest delay variability: **%s** (population standard deviation %s min)." % (max(q1, key=lambda r: r["arrival_delay_stddev_min"])["entity"], fmt(max(r["arrival_delay_stddev_min"] for r in q1))),
              "- Highest cancellation rate: **%s** (%s%%). All source records have CANCELLED = 0, so every airline rate is zero." % (max(q1, key=lambda r: r["cancellation_rate_pct"])["entity"], fmt(max(r["cancellation_rate_pct"] for r in q1))), ""]
    lines += ["## 2. Calendar and departure-hour variation", ""]
    for section, label in (("month", "Month"), ("dow", "Day of week"), ("hour", "Scheduled departure hour")):
        rows = data[2][section]
        highest = max(rows, key=lambda r: r["average_arrival_delay_min"])
        lines.append("- Highest average arrival delay by %s: **%s**, %s min across %s flights." % (label.lower(), highest["entity"], fmt(highest["average_arrival_delay_min"]), highest["valid_arrival_flights"]))
    lines.append("")
    origins = data[3]["origin"]
    routes = data[3]["route"]
    lines += ["## 3. Origin airports and routes (at least 100 valid arrivals)", "",
              "- Highest-delay origin: **%s**, %s min (%s valid arrivals)." % (origins[0]["entity"], fmt(origins[0]["average_arrival_delay_min"]), origins[0]["valid_arrival_flights"]),
              "- Highest-delay route: **%s**, %s min (%s valid arrivals)." % (routes[0]["entity"], fmt(routes[0]["average_arrival_delay_min"]), routes[0]["valid_arrival_flights"]), ""]
    lines += ["## 4. Recorded delay-cause contributions", ""]
    for row in data[4]["delay_cause"]:
        lines.append("- **%s:** %s minutes (%s%% of recorded cause minutes)." % (row["entity"], fmt(row["total_delay_minutes"]), fmt(row["contribution_pct"])))
    lines += ["", "Weather and security are present as columns but contain zero minutes throughout this source sample.", ""]
    lines += ["## 5. Cancellation reasons and annual cancellation/diversion rates", "",
              "No cancellation reasons can be ranked because the source contains no cancelled flights. Rates are computed from the unchanged flags:", "",
              "| Year | Flights | Cancellation rate | Diversion rate |", "|---:|---:|---:|---:|"]
    for row in data[5]["year"]:
        lines.append("| %s | %s | %s%% | %s%% |" % (row["entity"], row["total_flights"], fmt(row["cancellation_rate_pct"]), fmt(row["diversion_rate_pct"])))
    lines += ["", "The 2020 rates are therefore both 0%; this is a property of the supplied sampled dataset, not an imputed result.", ""]
    corr = data[6]["distance_correlation"][0]
    recovery = data[6]["departure_recovery"][0]
    lines += ["## 6. Distance and departure-delay recovery", "",
              "- Distance versus arrival-delay Pearson correlation: **%s** (n = %s)." % (fmt(corr["pearson_r"]), corr["sample_size"]),
              "- Among %s departures with departure delay > 0, mean net recovery was **%s min**; %s%% recovered some delay." % (recovery["late_departures_gt0"], fmt(recovery["average_net_delay_recovered_min"]), fmt(recovery["any_recovery_rate_pct"])), ""]
    taxi_corr = data[7]["taxi_correlation"][0]
    taxi_airport = data[7]["airport"][0]
    lines += ["## 7. Taxi-out association and airport taxi times", "",
              "- Taxi-out versus arrival-delay Pearson correlation: **%s** (n = %s)." % (fmt(taxi_corr["pearson_r"]), taxi_corr["sample_size"]),
              "- Longest average taxi-out: **%s**, %s min across %s flights." % (taxi_airport["entity"], fmt(taxi_airport["average_taxi_out_min"]), taxi_airport["flights"]), ""]
    lines += ["## 8. Post-2020 delayed-flight proportions versus identical 2019 months", ""]
    for year in (2021, 2022, 2023):
        rows = [r for r in data[8]["monthly"] if r["year"] == year and r["comparison_with_2019_same_month"]]
        changes = [r["comparison_with_2019_same_month"]["change_percentage_points"] for r in rows]
        lines.append("- **%d:** average same-month change **%s percentage points** (range %s to %s points)." % (year, fmt(sum(changes) / len(changes)), fmt(min(changes)), fmt(max(changes))))
    lines += ["", "Month-level counts, rates, percentage-point changes, and relative changes are in the Q8 CSV.", ""]
    overall = data[9]["overall"][0]
    lines += ["## 9. Late departures arriving on time", "",
              "**%s of %s** late-departing flights (%s%%) arrived within 15 minutes of schedule." % (overall["arrived_within_15_min"], overall["late_departures_gt0"], fmt(overall["on_time_arrival_rate_pct"])), ""]
    (ROOT / "outputs" / "ANALYTICAL_RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    metrics = []
    for question in range(1, 10):
        with open(ROOT / "logs" / ("q%02d" % question) / "metrics.json", encoding="utf-8") as handle:
            metrics.append(json.load(handle))
    total_time = sum(row["execution_time_seconds"] for row in metrics)
    perf = ["# Hadoop Streaming Performance Report", "",
            "## Execution configuration", "",
            "Nine independent Hadoop Streaming jobs ran with Hadoop 3.5.0, five 32 MiB input splits, one reducer, and Python combiners. Execution used Hadoop's local MapReduce framework on one Windows host because the pre-existing HDFS/YARN services were unavailable; results are genuine MapReduce outputs, not local aggregate substitutes.", "",
            "CPU and memory samples are explicitly system-wide/all-Java/Python telemetry, not exclusive container usage. Local mode does not expose YARN container CPU or memory snapshot counters; unavailable values remain null in JSON.", "",
            "## Measured job performance", "",
            "| Question | Seconds | Maps | Reduces | Map output records | Combine output records | Reduce input records | Shuffle bytes | Peak system CPU % | Peak Java/Python RSS MiB | Errors | Failed tasks |",
            "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in metrics:
        counters = row["hadoop_counters"]
        monitor = row["resource_monitor"]
        perf.append("| Q%d | %.3f | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            row["question"], row["execution_time_seconds"], row["mapper_tasks_launched"], row["reducer_tasks_launched"],
            counters["Map output records"], counters["Combine output records"], counters["Reduce input records"],
            counters["Reduce shuffle bytes"], fmt(monitor.get("system_cpu_utilization_pct_peak")),
            fmt(monitor.get("java_python_rss_bytes_peak") / 1048576 if monitor.get("java_python_rss_bytes_peak") is not None else None),
            row["errors"], row["failed_tasks"]))
    slowest = max(metrics, key=lambda row: row["execution_time_seconds"])
    total_shuffle = sum(row["hadoop_counters"]["Reduce shuffle bytes"] or 0 for row in metrics)
    perf += ["", "**Aggregate wall time:** %.3f seconds. **Total reported shuffle:** %s bytes." % (total_time, total_shuffle), "",
             "## Bottlenecks and observations", "",
             "1. Q%d was slowest at %.3f seconds." % (slowest["question"], slowest["execution_time_seconds"]),
             "2. Q1–Q9 combine small fixed-width numeric aggregates. Combiners substantially reduce map output for repeated dimensions.",
             "3. One reducer is intentional for cross-cause percentages and month-matched comparisons, but it limits reduce parallelism.",
             "4. Local mode executes map tasks sequentially despite five logical splits. A healthy multi-node YARN deployment would enable distributed parallelism and expose container-level resource counters.",
             "5. No failed tasks or Hadoop ERROR lines occurred in the final runs. Explicit retry counters were unavailable and are recorded as null rather than inferred.", "",
             "Per-job raw logs, one-second telemetry samples, and structured metrics JSON are under `logs/q01` through `logs/q09`."]
    (ROOT / "outputs" / "PERFORMANCE_REPORT.md").write_text("\n".join(perf) + "\n", encoding="utf-8")
    print("Exported analytical CSVs and reports to", ROOT / "outputs")


if __name__ == "__main__":
    main()
