#!/usr/bin/env python3
import csv
import os
import sys
import time
from datetime import datetime, timezone

import psutil


def main():
    output_path, stop_path, interval = sys.argv[1], sys.argv[2], float(sys.argv[3])
    psutil.cpu_percent(None)
    processes = []
    for process in psutil.process_iter(["name"]):
        if (process.info["name"] or "").lower() in {"java.exe", "python.exe"}:
            try:
                process.cpu_percent(None)
                processes.append(process)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    with open(output_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "timestamp_utc", "system_cpu_utilization_pct", "system_memory_utilization_pct",
            "system_memory_used_bytes", "system_disk_read_bytes_cumulative",
            "system_disk_write_bytes_cumulative", "java_python_process_count",
            "java_python_cpu_utilization_pct", "java_python_rss_bytes",
        ])
        while not os.path.exists(stop_path):
            disk = psutil.disk_io_counters()
            memory = psutil.virtual_memory()
            known_pids = {process.pid for process in processes}
            for process in psutil.process_iter(["name"]):
                if process.pid not in known_pids and (process.info["name"] or "").lower() in {"java.exe", "python.exe"}:
                    try:
                        process.cpu_percent(None)
                        processes.append(process)
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
            cpu = 0.0
            rss = 0
            count = 0
            for process in processes[:]:
                try:
                    if not process.is_running():
                        processes.remove(process)
                        continue
                    cpu += process.cpu_percent(None)
                    rss += process.memory_info().rss
                    count += 1
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    if process in processes:
                        processes.remove(process)
            writer.writerow([
                datetime.now(timezone.utc).isoformat(), psutil.cpu_percent(None), memory.percent,
                memory.used, disk.read_bytes if disk else None, disk.write_bytes if disk else None,
                count, cpu, rss,
            ])
            handle.flush()
            time.sleep(interval)


if __name__ == "__main__":
    main()
