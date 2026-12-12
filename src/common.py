"""Shared constants, grading tables, exact integer GPA math, and compact record I/O."""

from __future__ import annotations

import os
import struct
import threading
import time
from typing import Callable, Tuple

import psutil

REG_SEED = 225193
LAST_DIGIT_D = REG_SEED % 10  # 3
INITIAL_N = (LAST_DIGIT_D + 1) * 200_000  # 800,000

NUM_CLASSES = 20
NUM_COURSES = 40
COURSES_PER_STUDENT = 5

COURSE_CODES = tuple(f"C{k:02d}" for k in range(1, NUM_COURSES + 1))
COURSE_CREDITS = tuple((k % 4) + 1 for k in range(1, NUM_COURSES + 1))

# Grade order required for distribution.csv
GRADE_NAMES = ("A", "A-", "B+", "B", "B-", "C+", "C", "C-", "F")
GRADE_POINTS_X100 = (400, 367, 333, 300, 267, 233, 200, 167, 0)

# Compact 8-byte binary record layout: student_id (uint32), class_id, course_idx, credit_hours, marks (uint8 x4)
RECORD_STRUCT = struct.Struct("<IBBBB")
RECORD_SIZE = RECORD_STRUCT.size  # 8 bytes


def _build_marks_lookup() -> Tuple[Tuple[int, ...], Tuple[int, ...]]:
    grade_idx_table = []
    gp_table = []
    for marks in range(101):
        if marks >= 85:
            idx = 0
        elif marks >= 80:
            idx = 1
        elif marks >= 75:
            idx = 2
        elif marks >= 70:
            idx = 3
        elif marks >= 65:
            idx = 4
        elif marks >= 60:
            idx = 5
        elif marks >= 55:
            idx = 6
        elif marks >= 50:
            idx = 7
        else:
            idx = 8
        grade_idx_table.append(idx)
        gp_table.append(GRADE_POINTS_X100[idx])
    return tuple(grade_idx_table), tuple(gp_table)


MARKS_TO_GRADE_IDX, MARKS_TO_GP_X100 = _build_marks_lookup()


def round_half_up_gpa_x100(weighted_points_x100: int, total_credits: int) -> int:
    """Compute exact GPA*100 rounded half-up to 2 decimal places using whole-number math."""
    return (2 * weighted_points_x100 + total_credits) // (2 * total_credits)


def format_gpa_x100(gpa_x100: int) -> str:
    """Format scaled integer GPA (e.g. 300 -> '3.00')."""
    return f"{gpa_x100 // 100}.{gpa_x100 % 100:02d}"


def load_records_bytearray(csv_path: str) -> Tuple[bytearray, int, int]:
    """Read input.csv into a packed 8-byte-per-record bytearray before starting the timer."""
    pack = RECORD_STRUCT.pack
    file_size = os.path.getsize(csv_path)
    # Rough pre-estimate (~18 bytes/CSV line) avoids repeated small reallocations
    est_records = max(1, file_size // 17)
    chunks = []
    max_sid = 0
    n_records = 0

    with open(csv_path, "r", encoding="utf-8", buffering=1024 * 1024) as fh:
        header = fh.readline()
        if not header:
            raise ValueError(f"Empty CSV file: {csv_path}")
        batch = bytearray()
        batch_extend = batch.extend
        for line in fh:
            if not line.strip():
                continue
            parts = line.rstrip("\r\n").split(",")
            sid = int(parts[0])
            cid = int(parts[1])
            course_idx = int(parts[2][1:]) - 1
            cr = int(parts[3])
            marks = int(parts[4])
            batch_extend(pack(sid, cid, course_idx, cr, marks))
            if sid > max_sid:
                max_sid = sid
            n_records += 1
            if len(batch) >= 512 * 1024:
                chunks.append(bytes(batch))
                batch.clear()
        if batch:
            chunks.append(bytes(batch))

    _ = est_records
    buf = bytearray(n_records * RECORD_SIZE)
    offset = 0
    for c in chunks:
        end = offset + len(c)
        buf[offset:end] = c
        offset = end
    chunks.clear()
    return buf, n_records, max_sid


def write_outputs(
    out_dir: str,
    n_students: int,
    gpa_x100_arr,
    ranked_classes: list[list[tuple[int, int, int]]],
    dist_counts: list[int],
) -> None:
    """Write gpa.csv, ranks.csv, and distribution.csv in exact required order."""
    os.makedirs(out_dir, exist_ok=True)
    fmt = format_gpa_x100

    gpa_path = os.path.join(out_dir, "gpa.csv")
    with open(gpa_path, "w", encoding="utf-8", buffering=1024 * 1024, newline="\n") as fh:
        fh.write("student_id,gpa\n")
        lines = []
        for sid in range(1, n_students + 1):
            lines.append(f"{sid},{fmt(gpa_x100_arr[sid])}\n")
            if len(lines) >= 65536:
                fh.writelines(lines)
                lines.clear()
        if lines:
            fh.writelines(lines)

    ranks_path = os.path.join(out_dir, "ranks.csv")
    with open(ranks_path, "w", encoding="utf-8", buffering=1024 * 1024, newline="\n") as fh:
        fh.write("class_id,student_id,gpa,rank\n")
        lines = []
        for cid in range(1, NUM_CLASSES + 1):
            for sid, gpa_x100, rank in ranked_classes[cid]:
                lines.append(f"{cid},{sid},{fmt(gpa_x100)},{rank}\n")
                if len(lines) >= 65536:
                    fh.writelines(lines)
                    lines.clear()
        if lines:
            fh.writelines(lines)

    dist_path = os.path.join(out_dir, "distribution.csv")
    with open(dist_path, "w", encoding="utf-8", buffering=65536, newline="\n") as fh:
        fh.write("course_code,grade,count\n")
        for c_idx, code in enumerate(COURSE_CODES):
            base = c_idx * 9
            for g_idx, grade in enumerate(GRADE_NAMES):
                fh.write(f"{code},{grade},{dist_counts[base + g_idx]}\n")


class PeakMemoryMonitor:
    """Samples total RSS across parent and all child processes."""

    def __init__(self, interval_sec: float = 0.02) -> None:
        self.interval_sec = interval_sec
        self.peak_rss_bytes = 0
        self.peak_process_count = 1
        self._stop_event = threading.Event()
        self._proc = psutil.Process(os.getpid())
        self._thread = threading.Thread(target=self._run, daemon=True)

    def sample_once(self) -> None:
        try:
            total_rss = self._proc.memory_info().rss
            children = self._proc.children(recursive=True)
            count = 1
            for child in children:
                try:
                    total_rss += child.memory_info().rss
                    count += 1
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            if total_rss > self.peak_rss_bytes:
                self.peak_rss_bytes = total_rss
            if count > self.peak_process_count:
                self.peak_process_count = count
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    def _run(self) -> None:
        while not self._stop_event.is_set():
            self.sample_once()
            time.sleep(self.interval_sec)

    def __enter__(self) -> "PeakMemoryMonitor":
        self.sample_once()
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self._stop_event.set()
        self._thread.join(timeout=1.0)
        self.sample_once()

    @property
    def peak_mb(self) -> float:
        return self.peak_rss_bytes / (1024 * 1024)


def run_and_measure_rss(fn: Callable[[], dict]) -> tuple[dict, float, int]:
    """Run callable while tracking total RSS across parent + all spawned children."""
    with PeakMemoryMonitor() as mon:
        result = fn()
    return result, mon.peak_mb, mon.peak_process_count
