"""
Phase 3-E : Pandas implementation + benchmark
Task (agreed task for ALL four tools): per-airline statistics
    total_flights          = number of rows
    valid_arrivals         = rows where ARR_DELAY is not empty
    avg_arr_delay          = sum(ARR_DELAY) / valid_arrivals   (empty ARR_DELAY ignored)
    cancellation_rate_pct  = sum(CANCELLED) / total_flights * 100
Input  : flights_sample_3m.csv (or a subset made with --make-subsets)
Output : CSV  AIRLINE,total_flights,valid_arrivals,avg_arr_delay,cancellation_rate_pct
         (sorted by AIRLINE, avg / rate rounded to 4 decimals)

Usage
  python phase3E_pandas.py --make-subsets flights_sample_3m.csv --rows 100000 500000 1000000 3000000
  python phase3E_pandas.py --benchmark subsets/flights_100000.csv subsets/flights_500000.csv ... --repeats 3
  python phase3E_pandas.py --compare pandas_out_3000000.csv other_tool_output.csv
"""
import argparse, json, os, platform, statistics, sys, time
import pandas as pd

COLS = ["AIRLINE", "ARR_DELAY", "CANCELLED"]
OUT_COLS = ["AIRLINE", "total_flights", "valid_arrivals", "avg_arr_delay", "cancellation_rate_pct"]


def run_task(path):
    """Returns (result_df, read_seconds, compute_seconds)."""
    t0 = time.perf_counter()
    df = pd.read_csv(path, usecols=COLS,
                     dtype={"AIRLINE": "string", "ARR_DELAY": "float64", "CANCELLED": "float64"})
    t1 = time.perf_counter()
    g = df.groupby("AIRLINE", sort=True)
    res = g.agg(total_flights=("CANCELLED", "size"),
                valid_arrivals=("ARR_DELAY", "count"),
                sum_arr_delay=("ARR_DELAY", "sum"),
                n_cancelled=("CANCELLED", "sum"))
    res["avg_arr_delay"] = (res["sum_arr_delay"] / res["valid_arrivals"]).round(4)
    res["cancellation_rate_pct"] = (res["n_cancelled"] / res["total_flights"] * 100).round(4)
    res = res.reset_index()[OUT_COLS]
    t2 = time.perf_counter()
    return res, t1 - t0, t2 - t1


def make_subsets(src, rows_list, outdir="subsets"):
    """Byte-identical 'first N rows' files: every tool must read these same files."""
    os.makedirs(outdir, exist_ok=True)
    with open(src, "r", encoding="utf-8", newline="") as f:
        header = f.readline()
        outs = {n: open(os.path.join(outdir, f"flights_{n}.csv"), "w", encoding="utf-8", newline="")
                for n in rows_list}
        for o in outs.values():
            o.write(header)
        biggest = max(rows_list)
        for i, line in enumerate(f, 1):
            for n, o in outs.items():
                if i <= n:
                    o.write(line)
            if i >= biggest:
                break
        for o in outs.values():
            o.close()
    print("subsets written to", outdir)


def env_info():
    info = {"os": platform.platform(), "python": platform.python_version(),
            "pandas": pd.__version__, "cpu_count": os.cpu_count(), "processor": platform.processor()}
    try:
        import psutil
        info["ram_gb"] = round(psutil.virtual_memory().total / 1024 ** 3, 1)
    except ImportError:
        info["ram_gb"] = "install psutil to record"
    return info


def benchmark(paths, repeats):
    rows = []
    for p in paths:
        reads, comps = [], []
        for r in range(repeats):
            res, tr, tc = run_task(p)
            reads.append(tr); comps.append(tc)
            print(f"{os.path.basename(p)} run {r+1}/{repeats}: read={tr:.3f}s compute={tc:.3f}s total={tr+tc:.3f}s")
        n_rows = int(res["total_flights"].sum())
        out = f"pandas_out_{n_rows}.csv"
        res.to_csv(out, index=False)
        totals = [a + b for a, b in zip(reads, comps)]
        rows.append({"input": os.path.basename(p), "rows": n_rows,
                     "read_s_median": round(statistics.median(reads), 3),
                     "compute_s_median": round(statistics.median(comps), 3),
                     "total_s_median": round(statistics.median(totals), 3),
                     "total_s_min": round(min(totals), 3), "total_s_max": round(max(totals), 3),
                     "output_file": out})
    table = pd.DataFrame(rows).sort_values("rows")
    table.to_csv("benchmark_pandas.csv", index=False)
    with open("benchmark_env.json", "w") as f:
        json.dump(env_info(), f, indent=2)
    print("\n", table.to_string(index=False), "\n")
    print(json.dumps(env_info(), indent=2))


def compare(a_path, b_path, tol=1e-3):
    a = pd.read_csv(a_path).sort_values("AIRLINE").reset_index(drop=True)
    b = pd.read_csv(b_path).sort_values("AIRLINE").reset_index(drop=True)
    ok = list(a["AIRLINE"]) == list(b["AIRLINE"])
    if not ok:
        print("MISMATCH: airline sets differ", set(a["AIRLINE"]) ^ set(b["AIRLINE"])); return False
    for c in OUT_COLS[1:]:
        diff = (a[c] - b[c]).abs().max()
        print(f"{c:<24} max abs diff = {diff}")
        ok &= bool(diff <= (0 if "total" in c or "valid" in c else tol))
    print("RESULT:", "MATCH" if ok else "MISMATCH")
    return ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--make-subsets"); ap.add_argument("--rows", type=int, nargs="+")
    ap.add_argument("--benchmark", nargs="+"); ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--compare", nargs=2)
    a = ap.parse_args()
    if a.make_subsets:
        make_subsets(a.make_subsets, a.rows or [100000, 500000, 1000000, 3000000])
    elif a.benchmark:
        benchmark(a.benchmark, a.repeats)
    elif a.compare:
        sys.exit(0 if compare(*a.compare) else 1)
    else:
        ap.print_help()
