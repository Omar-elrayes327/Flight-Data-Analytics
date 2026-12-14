#!/usr/bin/env python3
import json
import math
import os
import sys

QUESTION = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ["QUESTION"])


def correlation(n, sx, sy, sxx, syy, sxy):
    numerator = n * sxy - sx * sy
    denominator = (n * sxx - sx * sx) * (n * syy - sy * sy)
    return numerator / math.sqrt(denominator) if denominator > 0 else None


def output(section, key, payload):
    print(section + "\t" + key + "\t" + json.dumps(payload, sort_keys=True))


def finalize(key, v):
    if QUESTION == 1:
        total, cancelled, valid, total_delay, delay_sq = v
        mean = total_delay / valid if valid else None
        variance = max(0.0, delay_sq / valid - mean * mean) if valid else None
        output("airline", key, {
            "total_flights": int(total), "cancelled_flights": int(cancelled),
            "cancellation_rate_pct": cancelled / total * 100,
            "valid_arrival_flights": int(valid), "average_arrival_delay_min": mean,
            "arrival_delay_stddev_min": math.sqrt(variance) if variance is not None else None,
        })
    elif QUESTION == 2:
        dimension, entity = key.split("|", 1)
        valid, delayed, total_delay = v
        output(dimension.lower(), entity, {
            "valid_arrival_flights": int(valid), "delayed_flights_gt15": int(delayed),
            "delayed_rate_pct": delayed / valid * 100 if valid else None,
            "average_arrival_delay_min": total_delay / valid if valid else None,
        })
    elif QUESTION == 3:
        dimension, entity = key.split("|", 1)
        total, valid, total_delay = v
        if valid >= 100:
            output(dimension.lower(), entity, {
                "total_flights": int(total), "valid_arrival_flights": int(valid),
                "average_arrival_delay_min": total_delay / valid,
            })
    elif QUESTION == 5:
        section, entity = key.split("|", 1)
        if section == "YEAR":
            total, cancelled, diverted = v
            output("year", entity, {
                "total_flights": int(total), "cancelled_flights": int(cancelled),
                "cancellation_rate_pct": cancelled / total * 100,
                "diverted_flights": int(diverted), "diversion_rate_pct": diverted / total * 100,
            })
        else:
            output("cancellation_reason", entity, {"cancelled_flights": int(v[0])})
    elif QUESTION == 6:
        section, entity = key.split("|", 1)
        if section == "CORR":
            n, sx, sy, sxx, syy, sxy = v
            output("distance_correlation", entity, {
                "sample_size": int(n), "pearson_r": correlation(n, sx, sy, sxx, syy, sxy),
                "average_distance_miles": sx / n, "average_arrival_delay_min": sy / n,
            })
        elif section == "BUCKET":
            n, distance, delay = v
            output("distance_bucket", entity, {
                "flights": int(n), "average_distance_miles": distance / n,
                "average_arrival_delay_min": delay / n,
            })
        else:
            n, dep, arr, net, recovered, positive = v
            output("departure_recovery", entity, {
                "late_departures_gt0": int(n), "average_departure_delay_min": dep / n,
                "average_arrival_delay_min": arr / n,
                "average_net_delay_recovered_min": net / n,
                "flights_with_any_recovery": int(recovered),
                "any_recovery_rate_pct": recovered / n * 100,
                "average_positive_recovery_when_recovered_min": positive / recovered if recovered else None,
            })
    elif QUESTION == 7:
        section, entity = key.split("|", 1)
        if section == "CORR":
            n, sx, sy, sxx, syy, sxy = v
            output("taxi_correlation", entity, {
                "sample_size": int(n), "pearson_r": correlation(n, sx, sy, sxx, syy, sxy),
                "average_taxi_out_min": sx / n, "average_arrival_delay_min": sy / n,
            })
        else:
            n, taxi, valid, arr = v
            output("airport", entity, {
                "flights": int(n), "average_taxi_out_min": taxi / n,
                "valid_arrival_flights": int(valid),
                "average_arrival_delay_min": arr / valid if valid else None,
            })
    elif QUESTION == 9:
        late, ontime = v
        section = "airline" if key.startswith("AIRLINE|") else "overall"
        entity = key.split("|", 1)[1] if section == "airline" else "ALL"
        output(section, entity, {
            "late_departures_gt0": int(late), "arrived_within_15_min": int(ontime),
            "on_time_arrival_rate_pct": ontime / late * 100,
        })


def main():
    deferred = {}
    duplicate_groups = 0
    duplicate_excess = 0
    current_key = None
    totals = None

    def finish():
        nonlocal duplicate_groups, duplicate_excess
        if current_key is None:
            return
        if QUESTION == 10 and current_key.startswith("DUPLICATE|"):
            if totals[0] > 1:
                duplicate_groups += 1
                duplicate_excess += int(totals[0]) - 1
        elif QUESTION in (4, 8, 10):
            deferred[current_key] = totals
        else:
            finalize(current_key, totals)

    for line in sys.stdin:
        key, separator, raw_values = line.rstrip("\r\n").partition("\t")
        if not separator:
            continue
        values = [float(item) for item in raw_values.split(",")]
        if key == current_key:
            totals = [left + right for left, right in zip(totals, values)]
        else:
            finish()
            current_key = key
            totals = values
    finish()

    if QUESTION == 4:
        grand_total = sum(values[0] for values in deferred.values())
        for cause, values in deferred.items():
            minutes, positive, recorded = values
            output("delay_cause", cause, {
                "total_delay_minutes": minutes,
                "contribution_pct": minutes / grand_total * 100 if grand_total else None,
                "delayed_flights_with_positive_cause": int(positive),
                "delayed_flights_with_recorded_cause": int(recorded),
            })
    elif QUESTION == 8:
        monthly = {key: values for key, values in deferred.items()}
        for key, values in sorted(monthly.items()):
            year, month = key.split("-")
            valid, delayed, total_delay = values
            baseline = monthly.get("2019-" + month)
            comparison = None
            if int(year) > 2020 and baseline:
                rate = delayed / valid * 100
                base_rate = baseline[1] / baseline[0] * 100
                comparison = {
                    "baseline_valid_arrival_flights": int(baseline[0]),
                    "baseline_delayed_rate_pct": base_rate,
                    "change_percentage_points": rate - base_rate,
                    "relative_change_pct": (rate - base_rate) / base_rate * 100 if base_rate else None,
                }
            output("monthly", key, {
                "year": int(year), "month": int(month), "valid_arrival_flights": int(valid),
                "delayed_flights_gt15": int(delayed),
                "delayed_rate_pct": delayed / valid * 100,
                "average_arrival_delay_min": total_delay / valid,
                "comparison_with_2019_same_month": comparison,
            })
    elif QUESTION == 10:
        total = int(deferred.get("SUMMARY|ALL", [0])[0])
        for key, values in deferred.items():
            section, entity = key.split("|", 1)
            if section == "DUPLICATE":
                if values[0] > 1:
                    duplicate_groups += 1
                    duplicate_excess += int(values[0]) - 1
            elif section == "MISSING":
                output("missing", entity, {
                    "missing_records": int(values[0]), "total_records": total,
                    "missing_rate_pct": values[0] / total * 100 if total else None,
                })
            elif section == "OUTLIER":
                output("outlier", entity, {
                    "outlier_records": int(values[0]), "total_records": total,
                    "outlier_rate_pct": values[0] / total * 100 if total else None,
                })
        output("duplicates", "EXACT_FULL_ROW", {
            "duplicate_groups": duplicate_groups, "duplicate_excess_records": duplicate_excess,
            "total_records": total, "duplicate_excess_rate_pct": duplicate_excess / total * 100 if total else None,
            "definition": "Occurrences beyond the first among byte-for-byte equivalent parsed CSV fields",
        })
        output("outlier_definition", "RULES", {
            "arrival_and_departure_delay": "value < -60 or value > 180 minutes",
            "taxi_out": "value > 60 minutes", "distance": "value > 3000 miles",
            "note": "Counts only; no records were changed or removed",
        })


if __name__ == "__main__":
    main()
