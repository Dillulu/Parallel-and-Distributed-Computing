"""Deterministic dataset generator for PDC Assignment #04 (Reg# 225193)."""

from __future__ import annotations

import argparse
import os
import random
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (
    COURSE_CODES,
    COURSE_CREDITS,
    COURSES_PER_STUDENT,
    INITIAL_N,
    NUM_CLASSES,
    NUM_COURSES,
    RECORD_SIZE,
    RECORD_STRUCT,
    REG_SEED,
)


def generate_input_csv(output_path: str, n_records: int, seed: int = REG_SEED) -> None:
    if n_records % COURSES_PER_STUDENT != 0:
        raise ValueError(f"N ({n_records}) must be divisible by {COURSES_PER_STUDENT}.")

    n_students = n_records // COURSES_PER_STUDENT
    rng = random.Random(seed)
    pack_into = RECORD_STRUCT.pack_into

    # Pack all records into 8 bytes each, then shuffle in-place via uint64 memoryview
    buf = bytearray(n_records * RECORD_SIZE)
    course_pool = list(range(NUM_COURSES))
    randint = rng.randint
    sample = rng.sample

    idx = 0
    for sid in range(1, n_students + 1):
        cid = randint(1, NUM_CLASSES)
        chosen_courses = sample(course_pool, COURSES_PER_STUDENT)
        for c_idx in chosen_courses:
            cr = COURSE_CREDITS[c_idx]
            marks = randint(0, 100)
            pack_into(buf, idx * RECORD_SIZE, sid, cid, c_idx, cr, marks)
            idx += 1

    # Fisher-Yates shuffle on 8-byte slots (zero extra memory overhead)
    view = memoryview(buf).cast("Q")
    randrange = rng.randrange
    for i in range(n_records - 1, 0, -1):
        j = randrange(i + 1)
        view[i], view[j] = view[j], view[i]
    view.release()

    out_dir = os.path.dirname(os.path.abspath(output_path))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    unpack_from = RECORD_STRUCT.unpack_from
    with open(output_path, "w", encoding="utf-8", buffering=1024 * 1024, newline="\n") as fh:
        fh.write("student_id,class_id,course_code,credit_hours,marks\n")
        lines = []
        for i in range(n_records):
            sid, cid, c_idx, cr, marks = unpack_from(buf, i * RECORD_SIZE)
            lines.append(f"{sid},{cid},{COURSE_CODES[c_idx]},{cr},{marks}\n")
            if len(lines) >= 65536:
                fh.writelines(lines)
                lines.clear()
        if lines:
            fh.writelines(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate shuffled input.csv using Reg# seed.")
    parser.add_argument("--records", type=int, default=INITIAL_N, help="Total records N (multiple of 5)")
    parser.add_argument("--seed", type=int, default=REG_SEED, help="Random seed (Reg# digits)")
    parser.add_argument("--out", type=str, default="input.csv", help="Output CSV path")
    args = parser.parse_args()

    t0 = time.perf_counter()
    generate_input_csv(args.out, args.records, args.seed)
    elapsed = time.perf_counter() - t0
    size_mb = os.path.getsize(args.out) / (1024 * 1024)
    print(
        f"Generated {args.out}: N={args.records:,} records "
        f"(S={args.records // 5:,} students), seed={args.seed}, "
        f"size={size_mb:.2f} MB in {elapsed:.2f}s"
    )


if __name__ == "__main__":
    main()
