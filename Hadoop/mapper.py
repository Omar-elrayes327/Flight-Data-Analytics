#!/usr/bin/env python3
import csv
import json
import os
import sys

QUESTION = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ["QUESTION"])
COL_MAP = {
    "year": 0, "month": 1, "day_name": 2, "dep_hour": 3, "airline": 4,
    "origin": 5, "dest": 6, "arr_delay": 7, "dep_delay": 8, "distance": 9,
    "taxi_out": 10, "taxi_in": 11, "cancelled": 12, "diverted": 13,
    "cancellation_code": 14, "delay_difference": 15, "flight_distance_category": 16,
    "delay_due_carrier": 17, "delay_due_weather": 18, "delay_due_nas": 19,
    "delay_due_security": 20, "delay_due_late_aircraft": 21,
}
MISSING = {"", "na", "nan", "null", "none"}


def value(row, name):
    index = COL_MAP.get(name, -1)
    return row[index].strip() if 0 <= index < len(row) else ""


def number(row, name):
    raw = value(row, name)
    if raw.lower() in MISSING:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def emit(key, *values):
    print(key + "\t" + ",".join(format(item, ".17g") for item in values))


def main():
    malformed = 0
    for row in csv.reader(sys.stdin):
        if not row or value(row, "airline").upper() == "AIRLINE":
            continue
        if len(row) != len(COL_MAP):
            malformed += 1
            continue

        airline = value(row, "airline")
        year = number(row, "year")
        month = number(row, "month")
        arr = number(row, "arr_delay")
        dep = number(row, "dep_delay")
        cancelled = number(row, "cancelled") == 1.0
        diverted = number(row, "diverted") == 1.0
        valid_arr = arr is not None and not cancelled
        arrival = arr if valid_arr else 0.0
        delayed = int(valid_arr and arr > 15.0)

        if QUESTION == 1:
            emit(airline, 1, int(cancelled), int(valid_arr), arrival,
                 arrival * arrival if valid_arr else 0.0)

        elif QUESTION == 2:
            stats = (int(valid_arr), delayed, arrival)
            if month is not None:
                emit("MONTH|%02d" % month, *stats)
            day_name = value(row, "day_name") or "UNKNOWN"
            emit("DOW|" + day_name, *stats)
            hour = number(row, "dep_hour")
            if hour is not None:
                emit("HOUR|%02d" % hour, *stats)

        elif QUESTION == 3:
            origin = value(row, "origin")
            dest = value(row, "dest")
            stats = (1, int(valid_arr), arrival)
            if origin:
                emit("ORIGIN|" + origin, *stats)
                if dest:
                    emit("ROUTE|" + origin + "->" + dest, *stats)

        elif QUESTION == 4 and delayed:
            for cause in ("carrier", "weather", "nas", "security", "late_aircraft"):
                minutes = number(row, "delay_due_" + cause)
                if minutes is not None:
                    emit(cause.upper(), minutes, int(minutes > 0), 1)

        elif QUESTION == 5:
            if year is not None:
                emit("YEAR|%d" % year, 1, int(cancelled), int(diverted))
            if cancelled:
                emit("REASON|" + (value(row, "cancellation_code") or "UNKNOWN"), 1)

        elif QUESTION == 6:
            distance = number(row, "distance")
            if valid_arr and distance is not None:
                emit("CORR|ALL", 1, distance, arr, distance * distance, arr * arr, distance * arr)
                if distance < 500:
                    bucket = "SHORT_<500"
                elif distance <= 1500:
                    bucket = "MEDIUM_500_1500"
                else:
                    bucket = "LONG_>1500"
                emit("BUCKET|" + bucket, 1, distance, arr)
            if valid_arr and dep is not None and dep > 0:
                net = dep - arr
                emit("RECOVERY|ALL", 1, dep, arr, net, int(net > 0), max(0.0, net))

        elif QUESTION == 7:
            taxi = number(row, "taxi_out")
            origin = value(row, "origin")
            if not cancelled and taxi is not None:
                if origin:
                    emit("AIRPORT|" + origin, 1, taxi, int(valid_arr), arrival)
                if valid_arr:
                    emit("CORR|ALL", 1, taxi, arr, taxi * taxi, arr * arr, taxi * arr)

        elif QUESTION == 8 and year is not None and month is not None and valid_arr:
            emit("%d-%02d" % (year, month), 1, delayed, arr)

        elif QUESTION == 9 and valid_arr and dep is not None and dep > 0:
            stats = (1, int(arr <= 15.0))
            emit("ALL", *stats)
            emit("AIRLINE|" + airline, *stats)

        elif QUESTION == 10:
            emit("SUMMARY|ALL", 1)
            for column, index in COL_MAP.items():
                missing = index >= len(row) or row[index].strip().lower() in MISSING
                emit("MISSING|" + column, int(missing))
            emit("DUPLICATE|" + json.dumps(row, ensure_ascii=False, separators=(",", ":")), 1)
            rules = (
                ("ARR_DELAY_OUTSIDE_-60_180", arr, arr is not None and (arr < -60 or arr > 180)),
                ("DEP_DELAY_OUTSIDE_-60_180", dep, dep is not None and (dep < -60 or dep > 180)),
                ("TAXI_OUT_GT_60", number(row, "taxi_out"), number(row, "taxi_out") is not None and number(row, "taxi_out") > 60),
                ("DISTANCE_GT_3000", number(row, "distance"), number(row, "distance") is not None and number(row, "distance") > 3000),
            )
            for name, _, condition in rules:
                emit("OUTLIER|" + name, int(condition))

    if malformed:
        sys.stderr.write("reporter:counter:Flight data,Malformed records,%d\n" % malformed)


if __name__ == "__main__":
    main()
