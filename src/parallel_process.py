"""Parallel multiprocessing implementation using zero-copy SharedMemory and private accumulators."""

from __future__ import annotations

import argparse
import array
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import shared_memory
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
    RECORD_SIZE,
    RECORD_STRUCT,
    load_records_bytearray,
    round_half_up_gpa_x100,
    write_outputs,
)


def _worker_scan_chunk(
    rec_shm_name: str,
    acc_shm_name: str,
    worker_idx: int,
    start_idx: int,
    end_idx: int,
    stride: int,
):
    """Phase 1: Grade a slice of records into this worker's private SharedMemory accumulator."""
    rec_shm = shared_memory.SharedMemory(name=rec_shm_name)
    acc_shm = shared_memory.SharedMemory(name=acc_shm_name)
    try:
        rec_view = memoryview(rec_shm.buf)[start_idx * RECORD_SIZE : end_idx * RECORD_SIZE]

        base = worker_idx * 4 * stride
        acc_buf = memoryview(acc_shm.buf)
        weighted_view = acc_buf[base : base + 2 * stride].cast("H")
        credit_view = acc_buf[base + 2 * stride : base + 3 * stride]
        class_view = acc_buf[base + 3 * stride : base + 4 * stride]

        dist_counts = [0] * (NUM_COURSES * 9)
        marks_to_grade = MARKS_TO_GRADE_IDX
        marks_to_gp = MARKS_TO_GP_X100

        for sid, cid, course_idx, cr, marks in RECORD_STRUCT.iter_unpack(rec_view):
            g_idx = marks_to_grade[marks]
            dist_counts[course_idx * 9 + g_idx] += 1
            weighted_view[sid] += marks_to_gp[marks] * cr
            credit_view[sid] += cr
            class_view[sid] = cid

        weighted_view.release()
        credit_view.release()
        class_view.release()
        acc_buf.release()
        rec_view.release()
        return dist_counts
    finally:
        rec_shm.close()
        acc_shm.close()


def _worker_reduce_students(
    acc_shm_name: str,
    num_scan_workers: int,
    stride: int,
    s_start: int,
    s_end: int,
):
    """Phase 2: Combine worker accumulators and compute GPAs for student slice [s_start, s_end)."""
    acc_shm = shared_memory.SharedMemory(name=acc_shm_name)
    try:
        acc_buf = memoryview(acc_shm.buf)
        w_views = []
        c_views = []
        cls_views = []
        for w in range(num_scan_workers):
            base = w * 4 * stride
            w_views.append(acc_buf[base : base + 2 * stride].cast("H"))
            c_views.append(acc_buf[base + 2 * stride : base + 3 * stride])
            cls_views.append(acc_buf[base + 3 * stride : base + 4 * stride])

        count = s_end - s_start
        gpa_chunk = array.array("H", [0]) * count
        local_buckets: list[list[tuple[int, int]]] = [[] for _ in range(NUM_CLASSES + 1)]
        rhu = round_half_up_gpa_x100

        if num_scan_workers == 1:
            wv = w_views[0]
            cv = c_views[0]
            clsv = cls_views[0]
            for i, sid in enumerate(range(s_start, s_end)):
                gpa_val = rhu(wv[sid], cv[sid])
                gpa_chunk[i] = gpa_val
                local_buckets[clsv[sid]].append((gpa_val, sid))
        else:
            for i, sid in enumerate(range(s_start, s_end)):
                w_sum = 0
                c_sum = 0
                cid = 0
                for w in range(num_scan_workers):
                    c_val = c_views[w][sid]
                    if c_val:
                        w_sum += w_views[w][sid]
                        c_sum += c_val
                        cid = cls_views[w][sid]
                gpa_val = rhu(w_sum, c_sum)
                gpa_chunk[i] = gpa_val
                local_buckets[cid].append((gpa_val, sid))

        for v in w_views:
            v.release()
        for v in c_views:
            v.release()
        for v in cls_views:
            v.release()
        acc_buf.release()
        return s_start, gpa_chunk.tobytes(), local_buckets
    finally:
        acc_shm.close()


def _worker_rank_class(args):
    """Phase 3: Sort and rank all students within one class (independent across classes)."""
    cid, bucket = args
    bucket.sort(key=lambda item: (-item[0], item[1]))
    ranked = []
    prev_gpa = -1
    current_rank = 0
    for idx, (gpa_val, sid) in enumerate(bucket):
        if gpa_val != prev_gpa:
            current_rank = idx + 1
            prev_gpa = gpa_val
        ranked.append((sid, gpa_val, current_rank))
    return cid, ranked


def process_parallel(rec_shm_name: str, n_records: int, n_students: int, workers: int):
    """Run parallel record scan, parallel student reduction/GPA, and parallel class ranking."""
    stride = n_students + 1
    acc_bytes = workers * 4 * stride
    acc_shm = shared_memory.SharedMemory(create=True, size=acc_bytes)

    try:
        # Zero-initialize SharedMemory accumulator buffer
        acc_shm.buf[:] = b"\x00" * acc_bytes

        rec_chunk = (n_records + workers - 1) // workers
        scan_tasks = []
        for w in range(workers):
            start_idx = w * rec_chunk
            if start_idx >= n_records:
                break
            end_idx = min(n_records, start_idx + rec_chunk)
            scan_tasks.append((rec_shm_name, acc_shm.name, w, start_idx, end_idx, stride))
        active_workers = len(scan_tasks)

        dist_total = [0] * (NUM_COURSES * 9)
        gpa_x100_arr = array.array("H", [0]) * stride
        class_buckets: list[list[tuple[int, int]]] = [[] for _ in range(NUM_CLASSES + 1)]

        with ProcessPoolExecutor(max_workers=workers) as executor:
            # Phase 1 (Parallel): Scan record slices into worker-private SharedMemory regions
            scan_futures = [executor.submit(_worker_scan_chunk, *t) for t in scan_tasks]
            for fut in scan_futures:
                local_dist = fut.result()
                for i in range(NUM_COURSES * 9):
                    dist_total[i] += local_dist[i]

            # Barrier 1 complete: all 5 records per student are accumulated.
            # Phase 2 (Parallel across student ID slices): Sum worker partials & compute GPAs
            stu_chunk = (n_students + active_workers - 1) // active_workers
            reduce_tasks = []
            for w in range(active_workers):
                s_start = 1 + w * stu_chunk
                if s_start > n_students:
                    break
                s_end = min(n_students + 1, s_start + stu_chunk)
                reduce_tasks.append((acc_shm.name, active_workers, stride, s_start, s_end))

            reduce_futures = [executor.submit(_worker_reduce_students, *t) for t in reduce_tasks]
            gpa_bytes_view = memoryview(gpa_x100_arr).cast("B")
            for fut in reduce_futures:
                s_start, gpa_chunk_bytes, local_buckets = fut.result()
                byte_start = s_start * 2
                gpa_bytes_view[byte_start : byte_start + len(gpa_chunk_bytes)] = gpa_chunk_bytes
                for cid in range(1, NUM_CLASSES + 1):
                    if local_buckets[cid]:
                        class_buckets[cid].extend(local_buckets[cid])
            gpa_bytes_view.release()

            # Barrier 2 complete: all GPAs in every class are ready.
            # Phase 3 (Parallel across 20 classes): Rank students inside each class
            ranked_classes: list[list[tuple[int, int, int]]] = [[] for _ in range(NUM_CLASSES + 1)]
            if workers == 1:
                for cid in range(1, NUM_CLASSES + 1):
                    _, ranked = _worker_rank_class((cid, class_buckets[cid]))
                    ranked_classes[cid] = ranked
            else:
                rank_tasks = [(cid, class_buckets[cid]) for cid in range(1, NUM_CLASSES + 1)]
                for cid, ranked in executor.map(_worker_rank_class, rank_tasks):
                    ranked_classes[cid] = ranked

        return gpa_x100_arr, ranked_classes, dist_total
    finally:
        acc_shm.close()
        acc_shm.unlink()


def run_parallel(input_path: str, out_dir: str, workers: int, write_files: bool = True) -> dict:
    with PeakMemoryMonitor() as mon:
        buf, n_records, n_students = load_records_bytearray(input_path)
        shm = shared_memory.SharedMemory(create=True, size=len(buf))
        try:
            shm.buf[: len(buf)] = buf
            del buf

            t0 = time.perf_counter()
            gpa_x100_arr, ranked_classes, dist_counts = process_parallel(
                shm.name, n_records, n_students, workers
            )
            elapsed = time.perf_counter() - t0
        finally:
            shm.close()
            shm.unlink()

        if write_files:
            write_outputs(out_dir, n_students, gpa_x100_arr, ranked_classes, dist_counts)

    return {
        "records": n_records,
        "students": n_students,
        "workers": workers,
        "elapsed_sec": elapsed,
        "peak_rss_mb": mon.peak_mb,
        "peak_procs": mon.peak_process_count,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Parallel multiprocessing processor for PDC Assignment #04.")
    parser.add_argument("--input", type=str, default="input.csv", help="Path to input.csv")
    parser.add_argument("--out-dir", type=str, default="output_parallel", help="Output directory for CSVs")
    parser.add_argument("--workers", type=int, default=4, choices=[1, 2, 4, 8], help="Number of worker processes")
    args = parser.parse_args()

    stats = run_parallel(args.input, args.out_dir, args.workers, write_files=True)
    print(
        f"[PARALLEL p={args.workers}] N={stats['records']:,}, S={stats['students']:,}, "
        f"processing_time={stats['elapsed_sec']:.4f}s, "
        f"peak_rss={stats['peak_rss_mb']:.2f} MB (procs={stats['peak_procs']})"
    )


if __name__ == "__main__":
    main()
