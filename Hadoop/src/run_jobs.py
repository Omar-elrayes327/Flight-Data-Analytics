#!/usr/bin/env python3
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "flights_clean_sampled_45pct.csv"
HADOOP_HOME = Path(os.environ.get("HADOOP_HOME", r"C:\hadoop\hadoop-3.5.0"))
HADOOP_CMD = HADOOP_HOME / "bin" / "hadoop.cmd"
COUNTER_NAMES = [
    "Launched map tasks", "Launched reduce tasks", "Failed map tasks", "Failed reduce tasks",
    "Killed map tasks", "Killed reduce tasks", "Map input records", "Map output records",
    "Map output bytes", "Map output materialized bytes", "Combine input records",
    "Combine output records", "Reduce input groups", "Reduce shuffle bytes",
    "Reduce input records", "Reduce output records", "Spilled Records", "Shuffled Maps",
    "Failed Shuffles", "Merged Map outputs", "GC time elapsed (ms)", "CPU time spent (ms)",
    "Physical memory (bytes) snapshot", "Virtual memory (bytes) snapshot",
    "Total committed heap usage (bytes)", "HDFS: Number of bytes read",
    "HDFS: Number of bytes written", "FILE: Number of bytes read", "FILE: Number of bytes written",
    "Total time spent by all maps in occupied slots (ms)",
    "Total time spent by all reduces in occupied slots (ms)",
]


def short_path(path):
    if os.name != "nt":
        return str(path)
    import ctypes
    buffer = ctypes.create_unicode_buffer(32768)
    result = ctypes.windll.kernel32.GetShortPathNameW(str(path), buffer, len(buffer))
    if not result:
        raise RuntimeError("Cannot resolve short path for " + str(path))
    return buffer.value


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def schema():
    with open(DATA, newline="", encoding="utf-8-sig") as handle:
        header = next(csv.reader(handle))
    return header, {name.strip().lower(): index for index, name in enumerate(header)}


def parse_counters(log_text):
    counters = {}
    for name in COUNTER_NAMES:
        matches = re.findall(r"^\s*" + re.escape(name) + r"=(\d+)\s*$", log_text, re.MULTILINE)
        counters[name] = int(matches[-1]) if matches else None
    return counters


def monitor_summary(path):
    if not path.exists():
        return {"available": False}
    with open(path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        return {"available": False, "sample_count": 0}

    def values(name):
        result = []
        for row in rows:
            try:
                result.append(float(row[name]))
            except (TypeError, ValueError):
                pass
        return result

    result = {"available": True, "sample_count": len(rows), "scope": "System-wide and all Java/Python processes, not exclusive job containers"}
    for name in ("system_cpu_utilization_pct", "system_memory_utilization_pct", "java_python_cpu_utilization_pct", "java_python_rss_bytes"):
        measurements = values(name)
        result[name + "_average"] = sum(measurements) / len(measurements) if measurements else None
        result[name + "_peak"] = max(measurements) if measurements else None
    for name in ("system_disk_read_bytes_cumulative", "system_disk_write_bytes_cumulative"):
        measurements = values(name)
        result[name.replace("_cumulative", "_delta")] = measurements[-1] - measurements[0] if len(measurements) > 1 else None
    return result


def run_question(question, run_dir, column_map):
    question_id = "q%02d" % question
    log_dir = ROOT / "logs" / question_id
    output_dir = ROOT / "outputs" / "hadoop" / run_dir.name / question_id
    raw_dir = ROOT / "outputs" / "raw"
    log_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    hadoop_log = log_dir / "hadoop.log"
    monitor_log = log_dir / "resource_samples.csv"
    stop_file = log_dir / "monitor.stop"
    if stop_file.exists():
        stop_file.unlink()
    monitor = subprocess.Popen(
        [sys.executable, str(ROOT / "src" / "resource_monitor.py"), str(monitor_log), str(stop_file), "1"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    streaming_jars = list((HADOOP_HOME / "share" / "hadoop" / "tools" / "lib").glob("hadoop-streaming-*.jar"))
    if not streaming_jars:
        raise RuntimeError("Hadoop Streaming JAR not found")
    command = [
        "cmd.exe", "/d", "/c", str(HADOOP_CMD), "jar", str(streaming_jars[0]),
        "-D", "fs.defaultFS=file:///", "-D", "mapreduce.framework.name=local",
        "-D", "hadoop.tmp.dir=C:/tmp/hadoop_mr/mapreduce",
        "-D", "mapreduce.jobtracker.staging.root.dir=file:///C:/tmp/hadoop_mr/staging",
        "-D", "mapreduce.job.local.dir=C:/tmp/hadoop_mr/local",
        "-D", "mapreduce.job.reduces=1", "-D", "mapreduce.job.name=Flight_Analytics_" + question_id.upper(),
        "-D", "mapreduce.input.fileinputformat.split.maxsize=33554432",
        "-D", "mapreduce.task.timeout=600000",
        "-file", short_path(ROOT / "src" / "mapper.py"),
        "-file", short_path(ROOT / "src" / "combiner.py"),
        "-file", short_path(ROOT / "src" / "reducer.py"),
        "-mapper", "python mapper.py " + str(question), "-combiner", "python combiner.py", "-reducer", "python reducer.py " + str(question),
        "-input", Path(short_path(DATA)).as_uri(),
        "-output", (Path(short_path(ROOT)) / "outputs" / "hadoop" / run_dir.name / question_id).as_uri(),
    ]
    started = datetime.now(timezone.utc)
    start = time.perf_counter()
    with open(hadoop_log, "w", encoding="utf-8") as log:
        return_code = subprocess.call(command, stdout=log, stderr=subprocess.STDOUT, cwd=ROOT)
    elapsed = time.perf_counter() - start
    ended = datetime.now(timezone.utc)
    stop_file.touch()
    monitor.wait(timeout=15)
    stop_file.unlink(missing_ok=True)
    log_text = hadoop_log.read_text(encoding="utf-8", errors="replace")
    part_files = sorted(output_dir.glob("part-*"))
    raw_path = raw_dir / (question_id + ".tsv")
    with open(raw_path, "wb") as destination:
        for part in part_files:
            with open(part, "rb") as source:
                shutil.copyfileobj(source, destination)
    counters = parse_counters(log_text)
    mapper_tasks = counters["Launched map tasks"]
    if mapper_tasks is None:
        mapper_tasks = max(0, len(re.findall(r"^\s*Map input records=\d+\s*$", log_text, re.MULTILINE)) - 1)
    reducer_tasks = counters["Launched reduce tasks"]
    if reducer_tasks is None:
        reducer_tasks = max(0, len(re.findall(r"^\s*Reduce input records=\d+\s*$", log_text, re.MULTILINE)) - 1)
    metrics = {
        "question": question, "question_id": question_id, "status": "SUCCESS" if return_code == 0 else "FAILED",
        "framework": "Hadoop Streaming local MapReduce framework (single-host, not YARN)",
        "started_utc": started.isoformat(), "ended_utc": ended.isoformat(), "execution_time_seconds": elapsed,
        "input_path": str(DATA), "input_size_bytes": DATA.stat().st_size,
        "input_sha256": run_dir.joinpath("input.sha256").read_text().strip(),
        "output_hdfs_or_file_uri": output_dir.as_uri(), "raw_result_path": str(raw_path),
        "output_result_size_bytes": raw_path.stat().st_size,
        "requested_reducers": 1, "configured_max_input_split_bytes": 33554432,
        "mapper_tasks_launched": mapper_tasks, "reducer_tasks_launched": reducer_tasks,
        "task_count_note": "Derived from per-task console counter blocks when Launched task counters are unavailable in local mode",
        "hadoop_counters": counters, "resource_monitor": monitor_summary(monitor_log),
        "errors": len(re.findall(r"\bERROR\b", log_text)),
        "warnings": len(re.findall(r"\bWARN(?:ING)?\b", log_text)),
        "failed_tasks": sum(counters[name] or 0 for name in ("Failed map tasks", "Failed reduce tasks")),
        "retries": None, "retry_note": "Explicit retry count unavailable in streaming console counters; killed/failed tasks are reported separately",
        "hadoop_log": str(hadoop_log), "resource_samples": str(monitor_log), "return_code": return_code,
    }
    with open(log_dir / "metrics.json", "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=2)
    if return_code != 0:
        raise RuntimeError(question_id + " failed; inspect " + str(hadoop_log))
    return metrics


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", default="1,2,3,4,5,6,7,8,9,10")
    parser.add_argument("--run-name", default=datetime.now(timezone.utc).strftime("run_%Y%m%dT%H%M%SZ"))
    args = parser.parse_args()
    header, column_map = schema()
    run_dir = ROOT / "outputs" / "hadoop" / args.run_name
    run_dir.mkdir(parents=True, exist_ok=False)
    digest = sha256(DATA)
    run_dir.joinpath("input.sha256").write_text(digest + "\n", encoding="utf-8")
    (ROOT / "logs").mkdir(exist_ok=True)
    with open(ROOT / "logs" / "dataset_schema.json", "w", encoding="utf-8") as handle:
        json.dump({"columns": header, "column_map": column_map, "data_rows_excluding_header": sum(1 for _ in open(DATA, "rb")) - 1,
                   "size_bytes": DATA.stat().st_size, "sha256": digest}, handle, indent=2)
    all_metrics = []
    for question in [int(item) for item in args.questions.split(",")]:
        print("Running Q%d..." % question, flush=True)
        metrics = run_question(question, run_dir, column_map)
        all_metrics.append(metrics)
        print("Q%d completed in %.3f seconds" % (question, metrics["execution_time_seconds"]), flush=True)
    if sha256(DATA) != digest:
        raise RuntimeError("Input checksum changed during execution")
    with open(ROOT / "logs" / ("execution_metrics_" + args.run_name + ".json"), "w", encoding="utf-8") as handle:
        json.dump(all_metrics, handle, indent=2)


if __name__ == "__main__":
    main()
