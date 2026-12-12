"""End-to-end benchmark runner: Size Rule, cProfile, 5-run medians, memory, and GNU diff."""

from __future__ import annotations

import cProfile
import io
import json
import os
import platform
import pstats
import re
import statistics
import subprocess
import sys
import time

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT_DIR, "src")
sys.path.insert(0, SRC_DIR)

from common import INITIAL_N, REG_SEED, load_records_bytearray
from generate_data import generate_input_csv
from serial_process import process_serial, run_serial

TRIALS = 5
WORKER_COUNTS = (1, 2, 4, 8)
GNU_DIFF = r"C:\Program Files\Git\usr\bin\diff.exe"


def find_gnu_diff() -> str:
    if os.path.exists(GNU_DIFF):
        return GNU_DIFF
    return "diff"


def get_cpu_info() -> dict:
    info = {
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "machine": platform.machine(),
        "logical_cores": os.cpu_count(),
        "cpu_model": platform.processor(),
        "physical_cores": None,
    }
    if sys.platform.startswith("win"):
        try:
            cmd = [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors | ConvertTo-Json",
            ]
            out = subprocess.check_output(cmd, text=True).strip()
            data = json.loads(out)
            if isinstance(data, list):
                data = data[0]
            info["cpu_model"] = data.get("Name", info["cpu_model"]).strip()
            info["physical_cores"] = data.get("NumberOfCores")
            info["logical_cores"] = data.get("NumberOfLogicalProcessors", info["logical_cores"])
        except Exception:
            pass
    return info


def apply_size_rule(input_path: str) -> tuple[int, list[dict]]:
    n = INITIAL_N
    history = []
    while True:
        print(f"[SIZE RULE] Generating N={n:,} (seed={REG_SEED})...")
        generate_input_csv(input_path, n, REG_SEED)
        res = run_serial(input_path, os.path.join(ROOT_DIR, "output_serial"), write_files=False)
        elapsed = res["elapsed_sec"]
        meets = elapsed >= 2.0
        history.append(
            {
                "n_records": n,
                "n_students": n // 5,
                "serial_sec": round(elapsed, 4),
                "peak_rss_mb": round(res["peak_rss_mb"], 2),
                "meets_2s_rule": meets,
            }
        )
        print(f"  -> N={n:,}: serial={elapsed:.4f}s, peak_rss={res['peak_rss_mb']:.2f} MB (meets>=2s: {meets})")
        if meets:
            return n, history
        n += 1_000_000


def profile_serial(input_path: str) -> list[dict]:
    buf, n_records, n_students = load_records_bytearray(input_path)
    profiler = cProfile.Profile()
    profiler.enable()
    process_serial(buf, n_students)
    profiler.disable()

    stream = io.StringIO()
    stats = pstats.Stats(profiler, stream=stream).sort_stats("cumtime")
    stats.print_stats(15)
    print("\n[cProfile Top Functions — Serial]\n" + stream.getvalue())

    top_rows = []
    for func, (cc, nc, tt, ct, callers) in sorted(
        stats.stats.items(), key=lambda kv: kv[1][3], reverse=True
    )[:10]:
        filename, lineno, func_name = func
        top_rows.append(
            {
                "function": f"{os.path.basename(filename)}:{lineno} ({func_name})",
                "calls": nc,
                "tottime_sec": round(tt, 4),
                "cumtime_sec": round(ct, 4),
            }
        )
    return top_rows


def run_subprocess_trial(cmd: list[str]) -> tuple[float, float, int]:
    out = subprocess.check_output(cmd, cwd=ROOT_DIR, text=True).strip()
    t_match = re.search(r"processing_time=([0-9.]+)s", out)
    m_match = re.search(r"peak_rss=([0-9.]+) MB", out)
    p_match = re.search(r"procs=(\d+)", out)
    if not t_match or not m_match:
        raise RuntimeError(f"Could not parse output: {out}")
    elapsed = float(t_match.group(1))
    peak_mb = float(m_match.group(1))
    procs = int(p_match.group(1)) if p_match else 1
    return elapsed, peak_mb, procs


def verify_diff(dir_a: str, dir_b: str) -> dict:
    diff_bin = find_gnu_diff()
    results = {}
    for fname in ("gpa.csv", "ranks.csv", "distribution.csv"):
        fa = os.path.join(dir_a, fname)
        fb = os.path.join(dir_b, fname)
        proc = subprocess.run([diff_bin, "-u", fa, fb], capture_output=True, text=True)
        results[fname] = {
            "exit_code": proc.returncode,
            "identical": proc.returncode == 0 and proc.stdout == "",
            "output_len": len(proc.stdout),
        }
    return results


def main() -> None:
    input_path = os.path.join(ROOT_DIR, "input.csv")
    serial_out = os.path.join(ROOT_DIR, "output_serial")

    cpu_info = get_cpu_info()
    print(f"[SYSTEM] {cpu_info}")

    final_n, size_history = apply_size_rule(input_path)
    profile_rows = profile_serial(input_path)

    # Run 5 trials for Serial
    serial_times = []
    serial_mems = []
    print(f"\n[BENCHMARK] Running Serial ({TRIALS} trials)...")
    for trial in range(1, TRIALS + 1):
        elapsed, peak_mb, _ = run_subprocess_trial(
            [sys.executable, os.path.join(SRC_DIR, "serial_process.py"), "--input", input_path, "--out-dir", serial_out]
        )
        serial_times.append(elapsed)
        serial_mems.append(peak_mb)
        print(f"  Serial trial {trial}: {elapsed:.4f}s, peak_rss={peak_mb:.2f} MB")

    serial_median = statistics.median(serial_times)
    serial_peak_mem = max(serial_mems)

    # Run 5 trials for Parallel p = 1, 2, 4, 8 + verify diff against serial
    parallel_results = {}
    diff_summary = {}

    for p in WORKER_COUNTS:
        p_out = os.path.join(ROOT_DIR, "output_parallel", f"p{p}")
        times = []
        mems = []
        procs_seen = 1
        print(f"\n[BENCHMARK] Running Parallel p={p} ({TRIALS} trials)...")
        for trial in range(1, TRIALS + 1):
            elapsed, peak_mb, procs = run_subprocess_trial(
                [
                    sys.executable,
                    os.path.join(SRC_DIR, "parallel_process.py"),
                    "--input",
                    input_path,
                    "--out-dir",
                    p_out,
                    "--workers",
                    str(p),
                ]
            )
            times.append(elapsed)
            mems.append(peak_mb)
            procs_seen = max(procs_seen, procs)
            print(f"  p={p} trial {trial}: {elapsed:.4f}s, peak_rss={peak_mb:.2f} MB (procs={procs})")

        median_t = statistics.median(times)
        speedup = serial_median / median_t
        efficiency = speedup / p
        amdahl_f = ((1.0 / speedup) - (1.0 / p)) / (1.0 - (1.0 / p)) if p > 1 else None

        parallel_results[str(p)] = {
            "workers": p,
            "trials_sec": [round(x, 4) for x in times],
            "median_sec": round(median_t, 4),
            "peak_rss_mb": round(max(mems), 2),
            "peak_procs": procs_seen,
            "speedup": round(speedup, 4),
            "efficiency": round(efficiency, 4),
            "amdahl_serial_fraction": round(amdahl_f, 4) if amdahl_f is not None else None,
        }
        diff_summary[str(p)] = verify_diff(serial_out, p_out)
        print(
            f"  -> p={p} median={median_t:.4f}s | S({p})={speedup:.3f} | "
            f"E({p})={efficiency*100:.1f}% | peak_rss={max(mems):.2f} MB | "
            f"diff_all_identical={all(v['identical'] for v in diff_summary[str(p)].values())}"
        )

    payload = {
        "cpu_info": cpu_info,
        "seed": REG_SEED,
        "final_n": final_n,
        "final_students": final_n // 5,
        "input_csv_mb": round(os.path.getsize(input_path) / (1024 * 1024), 2),
        "size_rule_history": size_history,
        "serial_profile_top": profile_rows,
        "serial": {
            "trials_sec": [round(x, 4) for x in serial_times],
            "median_sec": round(serial_median, 4),
            "peak_rss_mb": round(serial_peak_mem, 2),
        },
        "parallel": parallel_results,
        "diff_verification": diff_summary,
    }

    report_dir = os.path.join(ROOT_DIR, "report")
    os.makedirs(report_dir, exist_ok=True)
    out_json = os.path.join(report_dir, "benchmark_results.json")
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    print(f"\n[DONE] Saved full benchmark results to {out_json}")


if __name__ == "__main__":
    main()
