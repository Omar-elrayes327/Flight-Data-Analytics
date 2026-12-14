#!/usr/bin/env python3
import sys


def emit(key, values):
    print(key + "\t" + ",".join(format(value, ".17g") for value in values))


def main():
    current_key = None
    totals = None
    for line in sys.stdin:
        key, separator, raw_values = line.rstrip("\r\n").partition("\t")
        if not separator:
            continue
        try:
            values = [float(item) for item in raw_values.split(",")]
        except ValueError:
            continue
        if key == current_key and len(values) == len(totals):
            totals = [left + right for left, right in zip(totals, values)]
        else:
            if current_key is not None:
                emit(current_key, totals)
            current_key = key
            totals = values
    if current_key is not None:
        emit(current_key, totals)


if __name__ == "__main__":
    main()
