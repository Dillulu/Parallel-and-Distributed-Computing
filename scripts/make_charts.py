"""Generate clean academic figures for PDC Assignment #04 report."""

from __future__ import annotations

import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_PATH = os.path.join(ROOT_DIR, "report", "benchmark_results.json")
FIG_DIR = os.path.join(ROOT_DIR, "report", "figures")

TEAL_DARK = "#134E4A"
TEAL_PRIMARY = "#0F766E"
TEAL_ACCENT = "#14B8A6"
TEAL_LIGHT = "#F0FDFA"
SLATE = "#334155"
MUTED = "#64748B"
AMBER = "#D97706"
CORAL = "#E11D48"


def make_dependency_diagram(out_path: str) -> None:
    fig, ax = plt.subplots(figsize=(10.5, 6.2), dpi=220)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    def draw_box(x, y, w, h, title, subtitle, facecolor, edgecolor, title_color="white", sub_color="#E2E8F0"):
        box = patches.FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.6,rounding_size=1.6",
            linewidth=1.5,
            edgecolor=edgecolor,
            facecolor=facecolor,
        )
        ax.add_patch(box)
        ax.text(x + w / 2, y + h * 0.62, title, ha="center", va="center", fontsize=9.5, fontweight="bold", color=title_color)
        if subtitle:
            ax.text(x + w / 2, y + h * 0.28, subtitle, ha="center", va="center", fontsize=7.8, color=sub_color)

    def arrow(x1, y1, x2, y2, color=SLATE):
        ax.annotate(
            "",
            xy=(x2, y2),
            xytext=(x1, y1),
            arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.3", color=color, lw=1.4),
        )

    ax.text(50, 96.5, "Task Dependency & Parallelism Diagram (PDC Assignment #04)", ha="center", va="center", fontsize=12.5, fontweight="bold", color=TEAL_DARK)
    ax.text(50, 92.8, "Teal = Parallel Workers (p processes)   |   Amber = Synchronization Barrier   |   Slate = Serial I/O", ha="center", va="center", fontsize=8.5, color=MUTED)

    # Stage 0: Input Read (Serial, pre-timer)
    draw_box(24, 81, 52, 8, "Load input.csv into SharedMemory (Pre-Timer)", "5,800,000 shuffled records packed into 8 bytes/record (~44.3 MB)", SLATE, "#1E293B")

    # Stage 1: Parallel Scan
    worker_xs = [6, 29, 52, 75]
    for idx, wx in enumerate(worker_xs):
        label = f"Worker {idx + 1}" if idx < 3 else "Worker p"
        draw_box(wx, 62, 19, 11, f"Phase 1: {label}", "Grade N/p slice + local\ndist[360] & acc_shm", TEAL_PRIMARY, TEAL_DARK)
        arrow(50, 80.4, wx + 9.5, 73.7)

    # Barrier 1
    draw_box(16, 49.5, 68, 6.5, "Synchronization Barrier 1 + Merge dist[360] (Serial)", "Wait until all 5 scattered records per student are accumulated", "#FEF3C7", AMBER, title_color="#78350F", sub_color="#92400E")
    for wx in worker_xs:
        arrow(wx + 9.5, 61.3, 50, 56.7)

    # Stage 2: Parallel Student Reduce & GPA
    for idx, wx in enumerate(worker_xs):
        label = f"Worker {idx + 1}" if idx < 3 else "Worker p"
        draw_box(wx, 32, 19, 11, f"Phase 2: {label}", "Reduce S/p students,\nexact integer GPA, bucket", TEAL_PRIMARY, TEAL_DARK)
        arrow(50, 48.9, wx + 9.5, 43.7)

    # Barrier 2
    draw_box(16, 19.5, 68, 6.5, "Synchronization Barrier 2 + Merge Class Buckets (Serial)", "Wait until every GPA in all 20 classes is ready before ranking", "#FEF3C7", AMBER, title_color="#78350F", sub_color="#92400E")
    for wx in worker_xs:
        arrow(wx + 9.5, 31.3, 50, 26.7)

    # Stage 3: Parallel Class Ranking + Output
    draw_box(10, 4, 37, 9, "Phase 3: Parallel Class Ranking", "20 independent classes sorted & ranked", TEAL_ACCENT, TEAL_PRIMARY, title_color=TEAL_DARK, sub_color=TEAL_DARK)
    draw_box(53, 4, 37, 9, "Write Output CSVs (Post-Timer)", "gpa.csv, ranks.csv, distribution.csv", SLATE, "#1E293B")
    arrow(36, 18.9, 28.5, 13.7)
    arrow(47.5, 8.5, 52.3, 8.5)

    plt.tight_layout(pad=0.3)
    plt.savefig(out_path, dpi=220)
    plt.close(fig)


def make_speedup_efficiency_chart(data: dict, out_path: str) -> None:
    workers = [1, 2, 4, 8]
    speedups = [data["parallel"][str(p)]["speedup"] for p in workers]
    efficiencies = [data["parallel"][str(p)]["efficiency"] * 100 for p in workers]

    # Mean implied serial fraction from p=2,4,8
    s_vals = [data["parallel"][str(p)]["amdahl_serial_fraction"] for p in (2, 4, 8)]
    s_mean = sum(s_vals) / len(s_vals)
    amdahl_curve = [1.0 / (s_mean + (1.0 - s_mean) / p) for p in workers]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.3), dpi=220)

    # Left: Speedup vs Ideal vs Amdahl
    ax1.plot(workers, workers, "--", color=MUTED, linewidth=1.4, label="Ideal Linear S(p) = p")
    ax1.plot(workers, amdahl_curve, "-.", color=AMBER, linewidth=1.8, label=f"Amdahl Fit (s = {s_mean:.3f})")
    ax1.plot(workers, speedups, "o-", color=TEAL_PRIMARY, linewidth=2.4, markersize=7, label="Measured Speedup S(p)")
    ax1.axhline(2.0, color=CORAL, linestyle=":", linewidth=1.2, label="Target S(4) >= 2.0")
    for p, sp in zip(workers, speedups):
        offset_y = -15 if p == 2 else 9
        ax1.annotate(f"{sp:.2f}x", (p, sp), textcoords="offset points", xytext=(0, offset_y), ha="center", fontsize=8.5, fontweight="bold", color=TEAL_DARK)

    ax1.set_title("Speedup S(p) vs. Workers", fontsize=10.5, fontweight="bold", color=TEAL_DARK)
    ax1.set_xlabel("Worker Processes (p)", fontsize=9)
    ax1.set_ylabel("Speedup S(p)", fontsize=9)
    ax1.set_xticks(workers)
    ax1.set_ylim(0, 8.6)
    ax1.grid(True, linestyle="--", alpha=0.35)
    ax1.legend(fontsize=7.8, loc="upper left", frameon=True)

    # Right: Parallel Efficiency E(p)
    bars = ax2.bar([str(p) for p in workers], efficiencies, color=[TEAL_ACCENT, TEAL_PRIMARY, TEAL_PRIMARY, TEAL_DARK], width=0.52)
    for bar, eff in zip(bars, efficiencies):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2.2, f"{eff:.1f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color=TEAL_DARK)
    ax2.axhline(100, color=MUTED, linestyle="--", linewidth=1.1, label="Ideal 100%")
    ax2.set_title("Parallel Efficiency E(p) = S(p) / p", fontsize=10.5, fontweight="bold", color=TEAL_DARK)
    ax2.set_xlabel("Worker Processes (p)", fontsize=9)
    ax2.set_ylabel("Efficiency (%)", fontsize=9)
    ax2.set_ylim(0, 122)
    ax2.grid(True, axis="y", linestyle="--", alpha=0.35)
    ax2.legend(fontsize=8, loc="upper right")

    plt.tight_layout(pad=1.1)
    plt.savefig(out_path, dpi=220)
    plt.close(fig)


def make_time_memory_chart(data: dict, out_path: str) -> None:
    labels = ["Serial", "p=1", "p=2", "p=4", "p=8"]
    times = [data["serial"]["median_sec"]] + [data["parallel"][str(p)]["median_sec"] for p in (1, 2, 4, 8)]
    mems = [data["serial"]["peak_rss_mb"]] + [data["parallel"][str(p)]["peak_rss_mb"] for p in (1, 2, 4, 8)]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.1), dpi=220)

    # Left: Median Processing Time
    colors_t = [SLATE, TEAL_ACCENT, TEAL_PRIMARY, TEAL_PRIMARY, TEAL_DARK]
    bars1 = ax1.bar(labels, times, color=colors_t, width=0.55)
    for bar, t in zip(bars1, times):
        ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.05, f"{t:.3f}s", ha="center", va="bottom", fontsize=8.3, fontweight="bold", color=TEAL_DARK)
    ax1.axhline(2.0, color=CORAL, linestyle=":", linewidth=1.2, label="Size Rule Min (2.0s)")
    ax1.set_title("Median Processing Time (5 Runs)", fontsize=10.5, fontweight="bold", color=TEAL_DARK)
    ax1.set_ylabel("Seconds (lower is better)", fontsize=9)
    ax1.set_ylim(0, max(times) * 1.18)
    ax1.grid(True, axis="y", linestyle="--", alpha=0.35)
    ax1.legend(fontsize=8, loc="upper right")

    # Right: Peak RSS Memory across all processes
    bars2 = ax2.bar(labels, mems, color=colors_t, width=0.55)
    for bar, m in zip(bars2, mems):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 18, f"{m:.0f} MB", ha="center", va="bottom", fontsize=8.3, fontweight="bold", color=TEAL_DARK)
    ax2.axhline(1024, color=CORAL, linestyle="--", linewidth=1.4, label="1 GB Limit (1024 MB)")
    ax2.set_title("Peak Combined Memory (All Processes)", fontsize=10.5, fontweight="bold", color=TEAL_DARK)
    ax2.set_ylabel("Peak RSS (MB)", fontsize=9)
    ax2.set_ylim(0, 1180)
    ax2.grid(True, axis="y", linestyle="--", alpha=0.35)
    ax2.legend(fontsize=8, loc="upper left")

    plt.tight_layout(pad=1.1)
    plt.savefig(out_path, dpi=220)
    plt.close(fig)


def main() -> None:
    os.makedirs(FIG_DIR, exist_ok=True)
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        data = json.load(fh)

    dep_path = os.path.join(FIG_DIR, "dependency_diagram.png")
    se_path = os.path.join(FIG_DIR, "speedup_efficiency.png")
    tm_path = os.path.join(FIG_DIR, "time_memory.png")

    make_dependency_diagram(dep_path)
    make_speedup_efficiency_chart(data, se_path)
    make_time_memory_chart(data, tm_path)
    print(f"Generated figures:\n  {dep_path}\n  {se_path}\n  {tm_path}")


if __name__ == "__main__":
    main()
