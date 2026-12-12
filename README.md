# Parallel and Distributed Computing (CS-426) — Assignment #04

**Complex Computing Problem (CLO3 – GA04)**  
**Student:** Hamza Tahir (`225193`)  
**Instructor:** Dr. Umar Ishfaq  
**Campus:** Air University Kamra Campus (Fall 2026)

---

## Overview

This repository contains the generator, serial reference implementation, and parallel multiprocessing solution for **Assignment #04: Parallel Result Processing for the Examination Branch**.

- **Deterministic Dataset Seed:** `225193` (last digit `d = 3`, starting `N = 800,000`, scaled per the 2-second Size Rule to **`N = 5,800,000` records** / **`S = 1,160,000` students**).
- **Exact Correctness:** Whole-number integer scaling (`grade_points * 100`) and exact integer half-up division `(2 * num + den) // (2 * den)` guarantee zero floating-point drift across worker counts.
- **Low Memory Footprint:** Compact 8-byte binary packing (`<IBBBB`) inside zero-copy `multiprocessing.shared_memory.SharedMemory` keeps combined RSS across all 9 processes at **678.22 MB** (`< 1 GB` limit).
- **Target Met:** **`S(4) = 2.288x`** speedup on 4 workers (exceeds the `2.0x` target), scaling to **`2.745x`** on 8 workers.

---

## Repository Structure

```text
├── src/
│   ├── common.py             # Grade lookup tables, exact integer GPA math, SharedMemory & RSS helpers
│   ├── generate_data.py      # Deterministic shuffled input.csv generator (seed = 225193)
│   ├── serial_process.py     # Single-thread, single-process reference implementation
│   └── parallel_process.py   # Multiprocessing implementation (1, 2, 4, or 8 workers)
├── scripts/
│   ├── benchmark.py          # Size Rule probe, cProfile, 5-run median benchmarks, GNU diff check
│   └── make_charts.py        # Generates dependency diagram and performance charts
└── report/
    ├── figures/              # Dependency diagram and benchmark charts
    ├── generate_report.js    # Word (.docx) report generator
    └── Hamza_Tahir_225193_PDC_Assignment_04.docx
```

> Note: `input.csv` and generated output CSVs (`gpa.csv`, `ranks.csv`, `distribution.csv`) are excluded via `.gitignore` and can be regenerated deterministically using the commands below.

---

## Requirements

- **Python 3.10+** (tested on Python `3.13.11`)
- Packages: `psutil`, `matplotlib`

```bash
pip install psutil matplotlib
```

---

## Exact Commands to Run

### 1. Generate `input.csv` (Final `N = 5,800,000`, seed `225193`)
```bash
python src/generate_data.py --records 5800000 --seed 225193 --out input.csv
```

### 2. Run the Serial Reference Version
```bash
python src/serial_process.py --input input.csv --out-dir output_serial
```

### 3. Run the Parallel Version (`p = 1, 2, 4, 8` workers)
```bash
python src/parallel_process.py --input input.csv --out-dir output_parallel --workers 4
```

### 4. Verify Exact Output Equivalence (`diff`)

**On Ubuntu / Linux / Git Bash:**
```bash
diff -u output_serial/gpa.csv output_parallel/gpa.csv
diff -u output_serial/ranks.csv output_parallel/ranks.csv
diff -u output_serial/distribution.csv output_parallel/distribution.csv
```

**On Windows PowerShell (using GNU diff from Git for Windows):**
```powershell
& "C:\Program Files\Git\usr\bin\diff.exe" -u output_serial/gpa.csv output_parallel/gpa.csv
& "C:\Program Files\Git\usr\bin\diff.exe" -u output_serial/ranks.csv output_parallel/ranks.csv
& "C:\Program Files\Git\usr\bin\diff.exe" -u output_serial/distribution.csv output_parallel/distribution.csv
```
*(No output and exit code `0` confirm byte-for-byte identical files.)*

### 5. Reproduce Full Benchmarks & Charts
```bash
python scripts/benchmark.py
python scripts/make_charts.py
```

---

## Measured Summary (`N = 5,800,000`, AMD Ryzen 9 9900X, 12 Cores / 24 Threads)

| Mode | Workers (`p`) | Median Time (s) | Speedup `S(p)` | Efficiency `E(p)` | Peak RSS (MB) | `diff` Status |
|---|---:|---:|---:|---:|---:|---|
| Serial | 1 | 2.5942 | 1.000x | 100.0% | 280.32 | Reference |
| Parallel | 1 | 2.3789 | 1.091x | 109.1% | 353.27 | Identical |
| Parallel | 2 | 1.5881 | 1.634x | 81.7% | 438.87 | Identical |
| Parallel | 4 | 1.1338 | **2.288x** | 57.2% | 518.55 | Identical |
| Parallel | 8 | 0.9451 | 2.745x | 34.3% | 678.22 | Identical |
