#!/usr/bin/env python3
import csv
import json
import math
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "flights_clean_sampled_45pct.csv"
MISSING = {"", "na", "nan", "null", "none"}


def add(store, key, values):
    current = store.get(key)
    store[key] = values if current is None else [a + b for a, b in zip(current, values)]


def raw(question):
    result = {}
    with open(ROOT / "outputs" / "raw" / ("q%02d.tsv" % question), encoding="utf-8") as handle:
        for line in handle:
            section, entity, payload = line.rstrip("\r\n").split("\t", 2)
            result[(section, entity)] = json.loads(payload)
    return result


def pearson(v):
    n, sx, sy, sxx, syy, sxy = v
    denominator = (n * sxx - sx * sx) * (n * syy - sy * sy)
    return (n * sxy - sx * sy) / math.sqrt(denominator) if denominator > 0 else None


def main():
    stores = {name: {} for name in ("q1", "q2", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "missing", "outlier")}
    total_records = 0
    duplicate_db = ROOT / "outputs" / "validation_duplicates.sqlite"
    connection = sqlite3.connect(duplicate_db)
    connection.execute("PRAGMA journal_mode=OFF")
    connection.execute("CREATE TABLE duplicates (signature TEXT PRIMARY KEY, occurrences INTEGER NOT NULL)")
    with open(DATA, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        columns = reader.fieldnames
        for row in reader:
            total_records += 1
            signature = json.dumps([row[column] for column in columns], ensure_ascii=False, separators=(",", ":"))
            connection.execute("INSERT INTO duplicates VALUES (?,1) ON CONFLICT(signature) DO UPDATE SET occurrences=occurrences+1", (signature,))
            num = {name: float(row[name]) if row[name].strip() else None for name in columns if name not in {"DAY_NAME", "AIRLINE", "ORIGIN", "DEST", "CANCELLATION_CODE", "FLIGHT_DISTANCE_CATEGORY"}}
            arr = num["ARR_DELAY"]
            dep = num["DEP_DELAY"]
            cancelled = num["CANCELLED"] == 1
            diverted = num["DIVERTED"] == 1
            valid = arr is not None and not cancelled
            arrival = arr if valid else 0.0
            delayed = int(valid and arr > 15)
            add(stores["q1"], row["AIRLINE"], [1, int(cancelled), int(valid), arrival, arrival * arrival if valid else 0])
            for dimension, entity in (("month", "%02d" % num["MONTH"]), ("dow", row["DAY_NAME"]), ("hour", "%02d" % num["DEP_HOUR"])):
                add(stores["q2"], (dimension, entity), [int(valid), delayed, arrival])
            for dimension, entity in (("origin", row["ORIGIN"]), ("route", row["ORIGIN"] + "->" + row["DEST"])):
                add(stores["q3"], (dimension, entity), [1, int(valid), arrival])
            if delayed:
                for cause in ("CARRIER", "WEATHER", "NAS", "SECURITY", "LATE_AIRCRAFT"):
                    minutes = num["DELAY_DUE_" + cause]
                    if minutes is not None:
                        add(stores["q4"], cause, [minutes, int(minutes > 0), 1])
            add(stores["q5"], str(int(num["YEAR"])), [1, int(cancelled), int(diverted)])
            if cancelled:
                add(stores["q5"], "REASON|" + (row["CANCELLATION_CODE"] or "UNKNOWN"), [1])
            distance = num["DISTANCE"]
            if valid and distance is not None:
                add(stores["q6"], "CORR", [1, distance, arr, distance * distance, arr * arr, distance * arr])
                bucket = "SHORT_<500" if distance < 500 else ("MEDIUM_500_1500" if distance <= 1500 else "LONG_>1500")
                add(stores["q6"], "BUCKET|" + bucket, [1, distance, arr])
            if valid and dep is not None and dep > 0:
                net = dep - arr
                add(stores["q6"], "RECOVERY", [1, dep, arr, net, int(net > 0), max(0, net)])
                add(stores["q9"], "ALL", [1, int(arr <= 15)])
                add(stores["q9"], "AIRLINE|" + row["AIRLINE"], [1, int(arr <= 15)])
            taxi = num["TAXI_OUT"]
            if not cancelled and taxi is not None:
                add(stores["q7"], "AIRPORT|" + row["ORIGIN"], [1, taxi, int(valid), arrival])
                if valid:
                    add(stores["q7"], "CORR", [1, taxi, arr, taxi * taxi, arr * arr, taxi * arr])
            if valid:
                add(stores["q8"], "%d-%02d" % (num["YEAR"], num["MONTH"]), [1, delayed, arr])
            for column in columns:
                if row[column].strip().lower() in MISSING:
                    add(stores["missing"], column.lower(), [1])
            rules = {
                "ARR_DELAY_OUTSIDE_-60_180": arr is not None and (arr < -60 or arr > 180),
                "DEP_DELAY_OUTSIDE_-60_180": dep is not None and (dep < -60 or dep > 180),
                "TAXI_OUT_GT_60": taxi is not None and taxi > 60,
                "DISTANCE_GT_3000": distance is not None and distance > 3000,
            }
            for name, condition in rules.items():
                if condition:
                    add(stores["outlier"], name, [1])
    connection.commit()
    duplicate_groups, duplicate_excess = connection.execute("SELECT COUNT(*), COALESCE(SUM(occurrences-1),0) FROM duplicates WHERE occurrences>1").fetchone()
    connection.close()
    duplicate_db.unlink()

    expected = raw(1)
    checks = 0
    max_difference = 0.0

    def compare(actual, reference, label):
        nonlocal checks, max_difference
        checks += 1
        if actual is None or reference is None:
            if actual != reference:
                raise AssertionError(label + ": None mismatch")
            return
        difference = abs(actual - reference)
        max_difference = max(max_difference, difference)
        if difference > 1e-7 * max(1.0, abs(reference)):
            raise AssertionError("%s: actual %.17g expected %.17g" % (label, actual, reference))

    for entity, v in stores["q1"].items():
        actual = expected[("airline", entity)]
        compare(actual["total_flights"], v[0], "Q1 total")
        compare(actual["cancelled_flights"], v[1], "Q1 cancellations")
        compare(actual["valid_arrival_flights"], v[2], "Q1 valid")
        compare(actual["average_arrival_delay_min"], v[3] / v[2], "Q1 mean")
        compare(actual["arrival_delay_stddev_min"], math.sqrt(max(0, v[4] / v[2] - (v[3] / v[2]) ** 2)), "Q1 stddev")
        compare(actual["cancellation_rate_pct"], v[1] / v[0] * 100, "Q1 cancellation rate")

    expected = raw(2)
    for (section, entity), v in stores["q2"].items():
        actual = expected[(section, entity)]
        compare(actual["valid_arrival_flights"], v[0], "Q2 valid")
        compare(actual["delayed_flights_gt15"], v[1], "Q2 delayed")
        compare(actual["average_arrival_delay_min"], v[2] / v[0], "Q2 mean")

    expected = raw(3)
    qualifying = 0
    for (section, entity), v in stores["q3"].items():
        if v[1] >= 100:
            qualifying += 1
            actual = expected[(section, entity)]
            compare(actual["total_flights"], v[0], "Q3 total")
            compare(actual["average_arrival_delay_min"], v[2] / v[1], "Q3 mean")
    compare(len(expected), qualifying, "Q3 qualifying groups")

    expected = raw(4)
    cause_total = sum(v[0] for v in stores["q4"].values())
    for entity, v in stores["q4"].items():
        actual = expected[("delay_cause", entity)]
        compare(actual["total_delay_minutes"], v[0], "Q4 minutes")
        compare(actual["contribution_pct"], v[0] / cause_total * 100, "Q4 contribution")
        compare(actual["delayed_flights_with_positive_cause"], v[1], "Q4 positive")

    expected = raw(5)
    reason_count = 0
    for entity, v in stores["q5"].items():
        if entity.startswith("REASON|"):
            reason_count += 1
            compare(expected[("cancellation_reason", entity[7:])]["cancelled_flights"], v[0], "Q5 reasons")
        else:
            actual = expected[("year", entity)]
            compare(actual["total_flights"], v[0], "Q5 total")
            compare(actual["cancellation_rate_pct"], v[1] / v[0] * 100, "Q5 cancellation")
            compare(actual["diversion_rate_pct"], v[2] / v[0] * 100, "Q5 diversion")
    compare(sum(1 for section, _ in expected if section == "cancellation_reason"), reason_count, "Q5 reason groups")

    expected = raw(6)
    for key, v in stores["q6"].items():
        if key == "CORR":
            actual = expected[("distance_correlation", "ALL")]
            compare(actual["pearson_r"], pearson(v), "Q6 correlation")
            compare(actual["sample_size"], v[0], "Q6 correlation n")
        elif key.startswith("BUCKET|"):
            actual = expected[("distance_bucket", key[7:])]
            compare(actual["flights"], v[0], "Q6 bucket n")
            compare(actual["average_arrival_delay_min"], v[2] / v[0], "Q6 bucket mean")
        else:
            actual = expected[("departure_recovery", "ALL")]
            compare(actual["late_departures_gt0"], v[0], "Q6 recovery n")
            compare(actual["average_net_delay_recovered_min"], v[3] / v[0], "Q6 net recovery")
            compare(actual["any_recovery_rate_pct"], v[4] / v[0] * 100, "Q6 recovery rate")
            compare(actual["average_positive_recovery_when_recovered_min"], v[5] / v[4], "Q6 positive recovery")

    expected = raw(7)
    for key, v in stores["q7"].items():
        if key == "CORR":
            actual = expected[("taxi_correlation", "ALL")]
            compare(actual["pearson_r"], pearson(v), "Q7 correlation")
        else:
            actual = expected[("airport", key[8:])]
            compare(actual["average_taxi_out_min"], v[1] / v[0], "Q7 taxi")
            compare(actual["average_arrival_delay_min"], v[3] / v[2], "Q7 arrival")

    expected = raw(8)
    for entity, v in stores["q8"].items():
        actual = expected[("monthly", entity)]
        compare(actual["valid_arrival_flights"], v[0], "Q8 valid")
        compare(actual["delayed_rate_pct"], v[1] / v[0] * 100, "Q8 delayed")
        compare(actual["average_arrival_delay_min"], v[2] / v[0], "Q8 mean")
        year, month = entity.split("-")
        comparison = actual["comparison_with_2019_same_month"]
        if int(year) > 2020:
            baseline = stores["q8"]["2019-" + month]
            compare(comparison["change_percentage_points"], v[1] / v[0] * 100 - baseline[1] / baseline[0] * 100, "Q8 comparison")

    expected = raw(9)
    for key, v in stores["q9"].items():
        section, entity = ("overall", "ALL") if key == "ALL" else ("airline", key[8:])
        actual = expected[(section, entity)]
        compare(actual["late_departures_gt0"], v[0], "Q9 late")
        compare(actual["arrived_within_15_min"], v[1], "Q9 ontime")
        compare(actual["on_time_arrival_rate_pct"], v[1] / v[0] * 100, "Q9 rate")

    report = {
        "status": "PASS", "method": "Independent streaming standard-library recomputation of Q1-Q9",
        "source_records": total_records, "numerical_comparisons": checks,
        "maximum_absolute_difference": max_difference, "tolerance": "1e-7 relative, with absolute floor 1e-7",
        "source_sha256_note": "The execution runner verifies the source checksum before and after jobs",
    }
    with open(ROOT / "outputs" / "VALIDATION_REPORT.json", "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
