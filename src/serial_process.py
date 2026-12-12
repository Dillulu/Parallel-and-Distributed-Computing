"""Single-thread, single-process reference implementation for PDC Assignment #04."""

from __future__ import annotations

import argparse
import array
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (
    MARKS_TO_GP_X100,
    MARKS_TO_GRADE_IDX,
    NUM_CLASSES,
    NUM_COURSES,
    PeakMemoryMonitor,
    RECORD_STRUCT,
    load_records_bytearray,
    round_half_up_gpa_x100,
    write_outputs,
)


def process_serial(buf: bytearray, n_students: int):
    """Process all records in one thread/process (timed computation phase)."""
    weighted_sum = array.array("H", [0]) * (n_students + 1)
    credit_sum = bytearray(n_students + 1)
    student_class = bytearray(n_students + 1)
    dist_counts = [0] * (NUM_COURSES * 9)

    marks_to_grade = MARKS_TO_GRADE_IDX
    marks_to_gp = MARKS_TO_GP_X100

    # Step 1: Grade each record, accumulate student totals and course distributions
    for sid, cid, course_idx, cr, marks in RECORD_STRUCT.iter_unpack(buf):
        g_idx = marks_to_grade[marks]
        dist_counts[course_idx * 9 + g_idx] += 1
        weighted_sum[sid] += marks_to_gp[marks] * cr
        credit_sum[sid] += cr
        student_class[sid] = cid

    # Step 2: Compute each student's GPA (exact whole-number half-up rounding) and bucket by class
    gpa_x100_arr = array.array("H", [0]) * (n_students + 1)
    class_buckets: list[list[tuple[int, int]]] = [[] for _ in range(NUM_CLASSES + 1)]
    rhu = round_half_up_gpa_x100

    for sid in range(1, n_students + 1):
        gpa_val = rhu(weighted_sum[sid], credit_sum[sid])
        gpa_x100_arr[sid] = gpa_val
        class_buckets[student_class[sid]].append((gpa_val, sid))

    # Step 3: Rank students within each class (highest GPA = rank 1; ties share rank)
    ranked_classes: list[list[tuple[int, int, int]]] = [[] for _ in range(NUM_CLASSES + 1)]
    for cid in range(1, NUM_CLASSES + 1):
        bucket = class_buckets[cid]
        # Sort by GPA descending, then student_id ascending
        bucket.sort(key=lambda item: (-item[0], item[1]))
        ranked = []
        prev_gpa = -1
        current_rank = 0
        for idx, (gpa_val, sid) in enumerate(bucket):
            if gpa_val != prev_gpa:
                current_rank = idx + 1
                prev_gpa = gpa_val
            ranked.append((sid, gpa_val, current_rank))
        ranked_classes[cid] = ranked

    return gpa_x100_arr, ranked_classes, dist_counts


def run_serial(input_path: str, out_dir: str, write_files: bool = True) -> dict:
    with PeakMemoryMonitor() as mon:
        buf, n_records, n_students = load_records_bytearray(input_path)

        t0 = time.perf_counter()
        gpa_x100_arr, ranked_classes, dist_counts = process_serial(buf, n_students)
        elapsed = time.perf_counter() - t0

        if write_files:
            write_outputs(out_dir, n_students, gpa_x100_arr, ranked_classes, dist_counts)

    return {
        "records": n_records,
        "students": n_students,
        "elapsed_sec": elapsed,
        "peak_rss_mb": mon.peak_mb,
        "peak_procs": mon.peak_process_count,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Serial reference processor for PDC Assignment #04.")
    parser.add_argument("--input", type=str, default="input.csv", help="Path to input.csv")
    parser.add_argument("--out-dir", type=str, default="output_serial", help="Output directory for CSVs")
    args = parser.parse_args()

    stats = run_serial(args.input, args.out_dir, write_files=True)
    print(
        f"[SERIAL] N={stats['records']:,}, S={stats['students']:,}, "
        f"processing_time={stats['elapsed_sec']:.4f}s, "
        f"peak_rss={stats['peak_rss_mb']:.2f} MB"
    )


if __name__ == "__main__":
    main()
