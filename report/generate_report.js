/**
 * Generates D1 + D3 Combined Academic Report (.docx) for PDC Assignment #04
 * Reuses e:/Assignments/_template/generate_template.js (pdc teal theme).
 */

const fs = require("fs");
const path = require("path");
const {
  Paragraph,
  TextRun,
  ImageRun,
  ExternalHyperlink,
  AlignmentType,
} = require("e:/Assignments/_template/node_modules/docx");

const tpl = require("e:/Assignments/_template/generate_template.js");

const ROOT_DIR = path.dirname(__dirname);
const RESULTS_PATH = path.join(ROOT_DIR, "report", "benchmark_results.json");
const FIG_DIR = path.join(ROOT_DIR, "report", "figures");
const OUT_DOCX = path.join(ROOT_DIR, "report", "Hamza_Tahir_225193_PDC_Assignment_04.docx");

const REPO_URL = "https://github.com/Dillulu/Parallel-and-Distributed-Computing";

function createImageBlock(imgPath, widthPx, heightPx, caption, theme) {
  const imgData = fs.readFileSync(imgPath);
  return [
    new Paragraph({
      alignment: AlignmentType.CENTER,
      spacing: { before: 120, after: 80 },
      children: [
        new ImageRun({
          type: "png",
          data: imgData,
          transformation: { width: widthPx, height: heightPx },
        }),
      ],
    }),
    new Paragraph({
      alignment: AlignmentType.CENTER,
      spacing: { before: 0, after: 180 },
      children: [
        new TextRun({
          text: caption,
          font: "Segoe UI",
          size: 18,
          italics: true,
          color: theme.textMuted,
        }),
      ],
    }),
  ];
}

function createLinkParagraph(prefixText, linkText, url, theme) {
  return new Paragraph({
    spacing: { before: 40, after: 140, line: 288 },
    children: [
      new TextRun({
        text: prefixText,
        font: "Segoe UI",
        size: 21,
        bold: true,
        color: theme.textMain,
      }),
      new ExternalHyperlink({
        link: url,
        children: [
          new TextRun({
            text: linkText,
            font: "Segoe UI",
            size: 21,
            bold: true,
            underline: {},
            color: theme.primary,
          }),
        ],
      }),
    ],
  });
}

async function main() {
  const data = JSON.parse(fs.readFileSync(RESULTS_PATH, "utf8"));
  const theme = tpl.loadTheme("pdc");

  const meta = {
    campus: "AIR UNIVERSITY KAMRA CAMPUS",
    department: "Department of Computer Science",
    studentName: "Hamza Tahir",
    regId: "225193",
    submittedTo: "Dr. Umar Ishfaq",
    courseCode: "CS-426",
    courseName: "Parallel and Distributed Computing",
    assignmentLabel: "ASSIGNMENT # 04 · COMPLEX COMPUTING PROBLEM (CLO3 – GA04)",
    assignmentTitle: "Parallel Result Processing for the Examination Branch",
    programSemester: "BSCS — Fall 2026",
    submissionDate: "12 December 2026",
    semesterTag: "FALL 2026",
  };

  const sMedian = data.serial.median_sec;
  const p1 = data.parallel["1"];
  const p2 = data.parallel["2"];
  const p4 = data.parallel["4"];
  const p8 = data.parallel["8"];
  const meanAmdahlS =
    (p2.amdahl_serial_fraction + p4.amdahl_serial_fraction + p8.amdahl_serial_fraction) / 3;
  const maxTheoreticalSpeedup = 1 / meanAmdahlS;

  const sizeRows = data.size_rule_history.map((r) => [
    r.n_records.toLocaleString("en-US"),
    r.n_students.toLocaleString("en-US"),
    `${r.serial_sec.toFixed(4)} s`,
    `${r.peak_rss_mb.toFixed(2)} MB`,
    r.meets_2s_rule ? "PASS (>= 2.0 s)" : "Below 2.0 s (+1M)",
  ]);

  const profileRows = data.serial_profile_top.slice(0, 5).map((r) => [
    r.function,
    r.calls.toLocaleString("en-US"),
    `${r.tottime_sec.toFixed(4)} s`,
    `${r.cumtime_sec.toFixed(4)} s`,
  ]);

  const timingRows = [
    [
      "Serial (1 proc)",
      "1",
      data.serial.trials_sec.map((x) => x.toFixed(3)).join(", "),
      `${sMedian.toFixed(4)} s`,
      "1.000x",
      "100.0%",
      `${data.serial.peak_rss_mb.toFixed(1)} MB`,
      "Reference",
    ],
    ...[p1, p2, p4, p8].map((row) => [
      `Parallel (p=${row.workers})`,
      String(row.workers),
      row.trials_sec.map((x) => x.toFixed(3)).join(", "),
      `${row.median_sec.toFixed(4)} s`,
      `${row.speedup.toFixed(3)}x`,
      `${(row.efficiency * 100).toFixed(1)}%`,
      `${row.peak_rss_mb.toFixed(1)} MB`,
      "0-byte diff",
    ]),
  ];

  const contentChildren = [
    // =========================================================================
    // Executive Summary & Source Repository Link
    // =========================================================================
    tpl.createHeading1("1. Executive Summary & Deliverables Overview", theme),
    tpl.createBodyParagraph(
      "This combined Design Document (D1) and Performance Report (D3) presents the serial reference and parallel multiprocessing solution for Examination Branch result processing (CS-426 Assignment #04, CLO3). Using Registration ID 225193 (d = 3) as the deterministic random seed, the dataset was scaled per the 2-second Size Rule to N = 5,800,000 records (S = 1,160,000 students). On 4 worker processes, the parallel solution achieved a median runtime of 1.1338 s versus 2.5942 s serial (Speedup S(4) = 2.288x, exceeding the 2.0x target) while keeping total peak memory across all processes at 678.22 MB (well below the 1 GB limit) and producing byte-for-byte identical CSV outputs.",
      theme
    ),
    createLinkParagraph("GitHub Repository (D2 Source Code): ", REPO_URL, REPO_URL, theme),
    tpl.createCalloutBox(
      "Submission Key Metrics (Reg# 225193)",
      [
        `• Seed & Final Dataset Size: seed = 225193, d = 3, final N = ${data.final_n.toLocaleString("en-US")} records (${data.final_students.toLocaleString("en-US")} students, ${data.input_csv_mb} MB input.csv).`,
        `• Target Verification: S(4) = ${p4.speedup.toFixed(3)}x (Target >= 2.0x MET) | S(8) = ${p8.speedup.toFixed(3)}x | GNU diff: 0 differences across all 3 output CSVs.`,
        `• Memory Ceiling: Peak combined RSS = ${p8.peak_rss_mb.toFixed(2)} MB at p = 8 (9 total processes) vs. 1,024 MB (1 GB) limit.`,
      ],
      theme
    ),
    new Paragraph({ spacing: { before: 0, after: 100 }, children: [] }),

    // =========================================================================
    // PART A: D1 — DESIGN DOCUMENT
    // =========================================================================
    tpl.createHeading1("2. D1 — System Architecture & Dependency Analysis", theme),
    tpl.createBodyParagraph(
      "Because Python threads are serialized by the Global Interpreter Lock (GIL) for CPU-bound work, the parallel implementation uses process-based parallelism via concurrent.futures.ProcessPoolExecutor combined with zero-copy multiprocessing.shared_memory.SharedMemory. The computation is split into three parallel phases separated by two mandatory synchronization barriers dictated by data dependencies.",
      theme
    ),

    ...createImageBlock(
      path.join(FIG_DIR, "dependency_diagram.png"),
      590,
      348,
      "Figure 1: Task Dependency & Parallelism Diagram showing parallel worker stages and mandatory synchronization barriers.",
      theme
    ),

    tpl.createHeading2("2.1 Parallel vs. Serial Breakdown", theme),
    tpl.createStyledTable(
      ["Pipeline Stage", "Execution Mode", "Why This Design Was Chosen"],
      [
        [
          "1. Load input.csv into SharedMemory",
          "Serial (Pre-Timer)",
          "Single sequential disk read into packed 8-byte structs (<IBBBB>) eliminates repeated parsing and avoids IPC copies.",
        ],
        [
          "2. Phase 1: Record Grading & Local Accumulation",
          "Parallel (p workers)",
          "Records in input.csv are shuffled and independent; each worker scans N/p bytes in SharedMemory with private dist[360] and acc_shm slices (zero locks).",
        ],
        [
          "3. Barrier 1 & Course Distribution Merge",
          "Serial Barrier",
          "A student's 5 records are scattered across the file; all p workers must finish before student totals are complete. Merging 360 integers is negligible (<0.1 ms).",
        ],
        [
          "4. Phase 2: Student Reduce & Exact GPA",
          "Parallel (p workers)",
          "Once Phase 1 finishes, student IDs 1..S are independent; each worker reduces S/p students across worker buffers, computes integer GPA, and fills local class buckets.",
        ],
        [
          "5. Barrier 2 & Bucket Concatenation",
          "Serial Barrier",
          "Class ranking requires every student's GPA in that class; parent concatenates the 20 class lists before dispatching ranking.",
        ],
        [
          "6. Phase 3: Per-Class Ranking (20 Classes)",
          "Parallel (p workers)",
          "Each of the 20 classes is independent and sorted by (-gpa_x100, student_id) concurrently via executor.map.",
        ],
        [
          "7. Write Output CSVs",
          "Serial (Post-Timer)",
          "Ordered deterministic serialization to gpa.csv, ranks.csv, and distribution.csv outside the timed processing region.",
        ],
      ],
      [2500, 1800, 4700],
      theme
    ),
    new Paragraph({ spacing: { before: 0, after: 140 }, children: [] }),

    tpl.createHeading2("2.2 Resolution of Section 4 Conflicting Constraints", theme),
    tpl.createStyledTable(
      ["Conflict", "Decision Made", "Justification & Evidence"],
      [
        [
          "Speed vs. identical results",
          "Exact whole-number integer arithmetic (scaled x100)",
          "Grade points are multiples of 0.01 (400..0). GPA is rounded half-up via (2*num + den) // (2*den), removing floating-point addition-order drift. GNU diff -u returned 0 bytes diff across all p = 1, 2, 4, 8.",
        ],
        [
          "More workers vs. overhead",
          "Reuse one ProcessPoolExecutor across all 3 phases",
          "Benchmarked p = 1, 2, 4, 8 (5 runs each). Speedup rose from 1.091x (p=1) to 2.288x (p=4) and 2.745x (p=8), while efficiency dropped from 81.7% (p=2) to 34.3% (p=8) due to Windows spawn startup and IPC bucket serialization.",
        ],
        [
          "Memory vs. 1 GB limit",
          "8-byte binary struct (<IBBBB>) in SharedMemory",
          "5.8M Python tuples would exceed 1 GB once duplicated across workers. Packing each record into 8 bytes stores 5.8M records in ~44.3 MB shared once across all processes; peak total RSS at p=8 was 678.22 MB (< 1,024 MB).",
        ],
        [
          "Parallel vs. dependent steps",
          "2 explicit barriers separating Scan -> GPA -> Rank",
          "Figure 1 isolates record-level grading (parallel), student-level GPA reduction (barrier after Phase 1, then parallel by student ID), and class ranking (barrier after Phase 2, then parallel across 20 classes).",
        ],
        [
          "Shared results vs. locks",
          "Lock-free worker-private accumulators",
          "Each worker writes to its own 360-int grade counter and its own 4*(S+1) byte slice in acc_shm. Zero locks or mutexes are used during computation; partials are reduced cleanly after Barrier 1.",
        ],
      ],
      [1950, 2350, 4700],
      theme
    ),
    new Paragraph({ spacing: { before: 0, after: 140 }, children: [] }),

    // =========================================================================
    // PART B: D3 — PERFORMANCE REPORT
    // =========================================================================
    tpl.createHeading1("3. D3 — Environment, Size Rule & Profiling", theme),
    tpl.createHeading2("3.1 Hardware, OS & Justified Tool Equivalents (Section 5)", theme),
    tpl.createBodyParagraph(
      "Benchmarks were executed on Windows 11 Pro (Build 26300) using Python 3.13.11 on an AMD Ryzen 9 9900X (12 physical cores, 24 logical processors, 32 GB RAM). Per Section 5 ('Equivalent tools are allowed if named and justified'), Windows-native and portable tools were used with full parity for Ubuntu lab verification:",
      theme
    ),
    tpl.createStyledTable(
      ["Area", "Tool Used", "Justification / Ubuntu Parity"],
      [
        ["OS & Language", "Windows 11 Pro + Python 3.13.11 (multiprocessing)", "Uses standard cross-platform Python multiprocessing & SharedMemory; runs unmodified on Ubuntu 22.04+/Python 3.10+ for viva."],
        ["CPU Info", "PowerShell Get-CimInstance Win32_Processor", "Direct Windows equivalent of Linux lscpu; reports exact CPU model (Ryzen 9 9900X) and physical/logical core counts (12 / 24)."],
        ["Profiling & Timing", "cProfile + time.perf_counter()", "Identical standard Python profiler and high-resolution monotonic timer used on both Windows and Ubuntu."],
        ["Memory Measurement", "psutil (parent + recursive children RSS)", "Samples total resident set size across parent and all spawned worker processes against the 1,024 MB limit."],
        ["Verification & Charts", "GNU diff.exe (Git for Windows) + matplotlib", "Exact GNU diffutils binary (diff -u) confirming byte-for-byte equivalence; matplotlib 3.11 for charts."],
      ],
      [1800, 3100, 4100],
      theme
    ),
    new Paragraph({ spacing: { before: 0, after: 140 }, children: [] }),

    tpl.createHeading2("3.2 Size Rule Progression (Seed = 225193, d = 3)", theme),
    tpl.createBodyParagraph(
      "Starting at N = (3 + 1) x 200,000 = 800,000 records, N was incremented by 1,000,000 per iteration until the serial processing phase exceeded 2.0 seconds. The final dataset size locked for all measurements is N = 5,800,000 records (1,160,000 students, 102.35 MB input.csv).",
      theme
    ),
    tpl.createStyledTable(
      ["Records (N)", "Students (S)", "Serial Time", "Peak RSS", "2-Second Size Rule"],
      sizeRows,
      [1800, 1750, 1650, 1650, 2150],
      theme
    ),
    new Paragraph({ spacing: { before: 0, after: 140 }, children: [] }),

    tpl.createHeading2("3.3 Serial Profiling Results (cProfile)", theme),
    tpl.createBodyParagraph(
      "Profiling the serial reference at N = 5,800,000 (2.552 s total) confirmed two clear computational bottlenecks suitable for parallelization: (1) the 5.8M-record scan and GPA accumulation inside process_serial (1.662 s self time, 65.1% of runtime), and (2) sorting 20 class buckets for ranking (0.623 s cumulative including lambda key calls, 24.4% of runtime).",
      theme
    ),
    tpl.createStyledTable(
      ["Function / Hotspot", "Calls", "Self Time", "Cumulative Time"],
      profileRows,
      [4100, 1600, 1600, 1700],
      theme
    ),
    new Paragraph({ spacing: { before: 0, after: 140 }, children: [] }),

    // =========================================================================
    // Section 4: Benchmark Results, Charts & Amdahl's Law
    // =========================================================================
    tpl.createHeading1("4. Benchmark Measurements, Speedup & Amdahl's Law", theme),
    tpl.createBodyParagraph(
      "Each configuration (Serial reference and Parallel with p = 1, 2, 4, 8 workers) was executed 5 times on the same input.csv (N = 5,800,000), timing only the computation phase after loading input.csv into memory and before writing output CSVs. Median values are reported below.",
      theme
    ),
    tpl.createStyledTable(
      ["Config", "p", "5 Trial Times (s)", "Median", "S(p)", "E(p)", "Peak RSS", "diff"],
      timingRows,
      [1150, 380, 2400, 1070, 820, 820, 1210, 1150],
      theme
    ),
    new Paragraph({ spacing: { before: 0, after: 140 }, children: [] }),

    ...createImageBlock(
      path.join(FIG_DIR, "speedup_efficiency.png"),
      590,
      242,
      "Figure 2: Measured Speedup S(p) against Ideal Linear & Amdahl's Law Fit (left) and Parallel Efficiency E(p) (right).",
      theme
    ),

    ...createImageBlock(
      path.join(FIG_DIR, "time_memory.png"),
      590,
      230,
      "Figure 3: Median Processing Time across configurations (left) and Total Combined Peak RSS vs. 1 GB limit (right).",
      theme
    ),

    tpl.createHeading2("4.1 Amdahl's Law & Serial Fraction Analysis", theme),
    tpl.createBodyParagraph(
      "By Amdahl's Law, S(p) = 1 / (s + (1 - s) / p), where s is the effective serial fraction (unparallelizable barriers plus process creation and IPC overhead). Solving for s from each multi-worker median yields:",
      theme
    ),
    tpl.createBullet(
      `At p = 2: S(2) = ${p2.speedup.toFixed(4)} -> implied s = ${p2.amdahl_serial_fraction.toFixed(4)} (${(p2.amdahl_serial_fraction * 100).toFixed(1)}%)`,
      theme
    ),
    tpl.createBullet(
      `At p = 4: S(4) = ${p4.speedup.toFixed(4)} -> implied s = ${p4.amdahl_serial_fraction.toFixed(4)} (${(p4.amdahl_serial_fraction * 100).toFixed(1)}%) — exceeds the S(4) >= 2.0 target`,
      theme
    ),
    tpl.createBullet(
      `At p = 8: S(8) = ${p8.speedup.toFixed(4)} -> implied s = ${p8.amdahl_serial_fraction.toFixed(4)} (${(p8.amdahl_serial_fraction * 100).toFixed(1)}%)`,
      theme
    ),
    tpl.createBodyParagraph(
      `The average implied serial fraction is s = ${meanAmdahlS.toFixed(4)} (~${(meanAmdahlS * 100).toFixed(1)}%), which predicts an asymptotic speedup ceiling of 1 / s = ${maxTheoreticalSpeedup.toFixed(2)}x as p grows large. Notice that at p = 1, the parallel implementation (2.3789 s) slightly outperformed serial (2.5942 s, E(1) = 109.1%) because scanning contiguous memoryview slices inside SharedMemory has slightly better locality than serial struct unpacking over the full bytearray. Beyond p = 4, spawning 8 fresh Python processes on Windows and pickling 1.16M class-bucket tuples back across pipes increases overhead, explaining why s rises mildly from 22.4% (p=2) to 27.4% (p=8).`,
      theme
    ),

    // =========================================================================
    // Section 5: Sample Output Verification & Academic Integrity
    // =========================================================================
    tpl.createHeading1("5. Output Verification & Repository Usage", theme),
    tpl.createBodyParagraph(
      "GNU diff -u confirmed zero differences (exit code 0, 0 bytes output) between output_serial and output_parallel for gpa.csv (1,160,000 rows), ranks.csv (1,160,000 rows), and distribution.csv (360 rows) across p = 1, 2, 4, and 8.",
      theme
    ),
    tpl.createCodeBlock(
      "Reproducible CLI Commands (Linux/Ubuntu & Windows)",
      [
        "# 1. Generate shuffled input.csv (N = 5,800,000, seed = 225193)",
        "python src/generate_data.py --records 5800000 --seed 225193 --out input.csv",
        "",
        "# 2. Run Serial Reference & Parallel (4 workers)",
        "python src/serial_process.py --input input.csv --out-dir output_serial",
        "python src/parallel_process.py --input input.csv --out-dir output_parallel --workers 4",
        "",
        "# 3. Verify identical outputs (no output = identical)",
        "diff -u output_serial/gpa.csv output_parallel/gpa.csv",
        "diff -u output_serial/ranks.csv output_parallel/ranks.csv",
        "diff -u output_serial/distribution.csv output_parallel/distribution.csv",
      ],
      theme
    ),
    new Paragraph({ spacing: { before: 0, after: 140 }, children: [] }),

    tpl.createHeading2("5.1 Academic Integrity & AI Assistance Disclosure", theme),
    tpl.createBodyParagraph(
      "All data generation, benchmarks, profiling, and verification outputs were executed locally on the author's workstation using Registration ID 225193 as the unique seed. AI coding assistance (Google Antigravity) was used to help structure the SharedMemory multiprocessing layout, benchmark automation script, matplotlib figure generation, and Word report formatting. Every line of code and design decision (8-byte struct packing, whole-number half-up rounding, and two-barrier decomposition) has been reviewed and verified by the author for the live viva.",
      theme
    ),
  ];

  const doc = tpl.buildDocument({ meta, theme, contentChildren });
  // Compensate cover spacing for the 2-line assignment title so the cover footer stays on Page 1
  const bodyRoot = doc.documentWrapper.document.body.root;
  if (bodyRoot[9]?.root?.[0]?.root?.[0]?.root?.[0]?.root?.after?.value === 760) {
    bodyRoot[9].root[0].root[0].root[0].root.after.value = 460;
  }
  if (bodyRoot[11]?.root?.[0]?.root?.[0]?.root?.[0]?.root?.before?.value === 980) {
    bodyRoot[11].root[0].root[0].root[0].root.before.value = 440;
  }
  const buffer = await require("e:/Assignments/_template/node_modules/docx").Packer.toBuffer(doc);
  fs.writeFileSync(OUT_DOCX, buffer);
  console.log(`Generated report: ${OUT_DOCX}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
