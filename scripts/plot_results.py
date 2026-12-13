"""Γραφήματα αναφοράς από τα αποτελέσματα των πειραμάτων (Locust + Prometheus).

Είσοδος ανά run (prefix, π.χ. results/run1):
    <prefix>_stats_history.csv   από: locust --csv <prefix> --csv-full-history
    <prefix>_prometheus.csv      από: scripts/export_prometheus.py (προαιρετικό)

Έξοδος στο --out (default docs/report/figures):
    timeline_<run>.png   φορτίο, req/s, replicas, p95, CPU στον ίδιο άξονα χρόνου
    compare.png          Run 1 vs Run 2: replicas, p95, CPU ανά pod
    summary.csv / .md    συνοπτικός πίνακας για την αναφορά

Τρέξιμο:
    uv sync --group analysis
    uv run --group analysis python scripts/plot_results.py
    # ή με δικά σου runs:
    uv run --group analysis python scripts/plot_results.py \
        --run "Run 1 – CPU 70%=results/run1" --run "Run 2 – RPS 10=results/run2-rps"
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # χωρίς παράθυρο: μόνο αρχεία PNG
import matplotlib.pyplot as plt
import pandas as pd

DEFAULT_RUNS = [
    "Run 1 – HPA CPU 70%=results/run1",
    "Run 2 – HPA RPS 10/pod=results/run2-rps",
]
CPU_REQUEST_CORES = 0.25  # requests.cpu: 250m -> 100% για το HPA
SEGMENT_NAME = "segment.ts"  # name= στο locustfile

# Σταθερή σειρά χρωμάτων ανά run (το χρώμα ακολουθεί το run, όχι τη θέση)
COLORS = ["#257de0", "#f47230", "#00b894", "#6a4ce2"]
TEXT = "#191919"
MUTED = "#666666"
GRID = "#e6e6e6"


@dataclass
class Run:
    label: str
    prefix: Path
    locust: pd.DataFrame  # Aggregated + segment γραμμές, στήλη minutes
    prom: pd.DataFrame | None  # στήλη minutes + μετρικές Prometheus

    @property
    def slug(self) -> str:
        return re.sub(r"[^a-z0-9]+", "-", self.prefix.name.lower()).strip("-")


def parse_run(spec: str) -> tuple[str, Path]:
    if "=" not in spec:
        raise SystemExit(f"--run θέλει 'Label=prefix', πήρα: {spec}")
    label, prefix = spec.split("=", 1)
    return label.strip(), Path(prefix.strip())


def load_run(label: str, prefix: Path) -> Run:
    history = prefix.with_name(prefix.name + "_stats_history.csv")
    if not history.exists():
        raise SystemExit(
            f"Δεν βρέθηκε {history}. Τρέξε το Locust με --csv-full-history."
        )
    df = pd.read_csv(history, na_values=["N/A"])
    df = df[df["Name"].isin(["Aggregated", SEGMENT_NAME])].copy()
    t0 = df["Timestamp"].min()
    df["minutes"] = (df["Timestamp"] - t0) / 60

    prom_path = prefix.with_name(prefix.name + "_prometheus.csv")
    prom = None
    if prom_path.exists():
        prom = pd.read_csv(prom_path)
        prom["minutes"] = (prom["timestamp"] - t0) / 60
        prom = prom[
            (prom["minutes"] >= -0.5) & (prom["minutes"] <= df["minutes"].max() + 1)
        ]
    else:
        print(f"[προσοχή] {prom_path} λείπει: χωρίς replicas/CPU για το {label}")
    return Run(label, prefix, df, prom)


def style_axis(ax: plt.Axes, ylabel: str) -> None:
    ax.set_ylabel(ylabel, color=MUTED, fontsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=8)


def segment_rows(run: Run) -> pd.DataFrame:
    return run.locust[run.locust["Name"] == SEGMENT_NAME]


def aggregated_rows(run: Run) -> pd.DataFrame:
    return run.locust[run.locust["Name"] == "Aggregated"]


def plot_timeline(run: Run, color: str, out: Path) -> Path:
    """Ένα run, πέντε panels με κοινό άξονα χρόνου: αιτία -> απόφαση -> αποτέλεσμα."""
    agg, seg = aggregated_rows(run), segment_rows(run)
    has_prom = run.prom is not None
    n = 5 if has_prom else 3
    fig, axes = plt.subplots(n, 1, figsize=(9, 1.9 * n), sharex=True)

    ax = axes[0]
    ax.plot(agg["minutes"], agg["User Count"], color=color, linewidth=2)
    style_axis(ax, "Θεατές (Locust)")

    ax = axes[1]
    ax.plot(seg["minutes"], seg["Requests/s"], color=color, linewidth=2)
    style_axis(ax, "Segment req/s")

    ax = axes[2]
    ax.plot(seg["minutes"], seg["95%"], color=color, linewidth=2)
    style_axis(ax, "p95 segment (ms)")

    if has_prom:
        assert run.prom is not None
        ax = axes[3]
        ax.step(
            run.prom["minutes"],
            run.prom["replicas"],
            where="post",
            color=color,
            linewidth=2,
        )
        style_axis(ax, "Replicas")
        ax.set_ylim(0, max(10.5, run.prom["replicas"].max() + 0.5))

        ax = axes[4]
        cpu_pct = run.prom["cpu_cores_per_pod"] / CPU_REQUEST_CORES * 100
        ax.plot(run.prom["minutes"], cpu_pct, color=color, linewidth=2)
        if "CPU" in run.label:  # η γραμμή στόχου έχει νόημα μόνο για το CPU HPA
            ax.axhline(70, color=MUTED, linewidth=1, linestyle="--")
            ax.annotate(
                "στόχος HPA CPU 70%",
                xy=(0, 70),
                xytext=(2, 4),
                textcoords="offset points",
                fontsize=8,
                color=MUTED,
            )
        style_axis(ax, "CPU/pod (% request)")

    axes[-1].set_xlabel(
        "Χρόνος από την αρχή του πειράματος (λεπτά)", color=MUTED, fontsize=9
    )
    fig.suptitle(run.label, color=TEXT, fontsize=12, x=0.01, ha="left")
    fig.tight_layout()
    path = out / f"timeline_{run.slug}.png"
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def plot_compare(runs: list[Run], out: Path) -> Path:
    """Small multiples: ίδιο φορτίο, διαφορετική πολιτική HPA."""
    panels: list[tuple[str, str]] = [("users", "Θεατές"), ("p95", "p95 segment (ms)")]
    if all(r.prom is not None for r in runs):
        panels[1:1] = [("replicas", "Replicas")]
        panels.append(("cpu", "CPU/pod (% request)"))
    fig, axes = plt.subplots(
        len(panels), 1, figsize=(9, 2.1 * len(panels)), sharex=True
    )

    for i, run in enumerate(runs):
        color = COLORS[i % len(COLORS)]
        agg, seg = aggregated_rows(run), segment_rows(run)
        for ax, (key, _) in zip(axes, panels, strict=True):
            if key == "users":
                ax.plot(
                    agg["minutes"],
                    agg["User Count"],
                    color=color,
                    linewidth=2,
                    label=run.label,
                )
            elif key == "p95":
                ax.plot(seg["minutes"], seg["95%"], color=color, linewidth=2)
            elif key == "replicas" and run.prom is not None:
                ax.step(
                    run.prom["minutes"],
                    run.prom["replicas"],
                    where="post",
                    color=color,
                    linewidth=2,
                )
            elif key == "cpu" and run.prom is not None:
                ax.plot(
                    run.prom["minutes"],
                    run.prom["cpu_cores_per_pod"] / CPU_REQUEST_CORES * 100,
                    color=color,
                    linewidth=2,
                )

    for ax, (_, ylabel) in zip(axes, panels, strict=True):
        style_axis(ax, ylabel)
    axes[0].legend(frameon=False, fontsize=9, loc="upper right")
    axes[-1].set_xlabel(
        "Χρόνος από την αρχή του πειράματος (λεπτά)", color=MUTED, fontsize=9
    )
    fig.suptitle(
        "Σύγκριση πολιτικών autoscaling με το ίδιο φορτίο",
        color=TEXT,
        fontsize=12,
        x=0.01,
        ha="left",
    )
    fig.tight_layout()
    path = out / "compare.png"
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def summarize(run: Run) -> dict[str, object]:
    agg, seg = aggregated_rows(run), segment_rows(run)
    last = agg.iloc[-1]
    peak = seg[seg["User Count"] == seg["User Count"].max()]
    row: dict[str, object] = {
        "run": run.label,
        "max_users": int(agg["User Count"].max()),
        "segment_rps_peak_median": round(float(peak["Requests/s"].median()), 1),
        "p95_ms_max": float(seg["95%"].max()),
        "p95_ms_median": float(seg["95%"].median()),
        "requests_total": int(last["Total Request Count"]),
        "failures_total": int(last["Total Failure Count"]),
    }
    if run.prom is not None:
        cpu = run.prom["cpu_cores_per_pod"] / CPU_REQUEST_CORES * 100
        row["max_replicas"] = int(run.prom["replicas"].max())
        row["cpu_pct_max"] = round(float(cpu.max()), 1)
        # pod-minutes: «κόστος» = εμβαδόν κάτω από την καμπύλη replicas
        step_min = run.prom["minutes"].diff().median()
        row["pod_minutes"] = round(float(run.prom["replicas"].sum() * step_min), 1)
    return row


def write_summary(runs: list[Run], out: Path) -> Path:
    table = pd.DataFrame([summarize(r) for r in runs])
    table.to_csv(out / "summary.csv", index=False)
    header = "| " + " | ".join(table.columns) + " |"
    sep = "| " + " | ".join("---" for _ in table.columns) + " |"
    lines = [header, sep]
    lines += [
        "| " + " | ".join(str(v) for v in row) + " |"
        for row in table.itertuples(index=False)
    ]
    path = out / "summary.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--run", action="append", help="'Label=results/prefix' (πολλές φορές)"
    )
    parser.add_argument("--out", type=Path, default=Path("docs/report/figures"))
    args = parser.parse_args()

    runs = [load_run(*parse_run(s)) for s in (args.run or DEFAULT_RUNS)]
    args.out.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.titlesize": 10})

    for i, run in enumerate(runs):
        print(plot_timeline(run, COLORS[i % len(COLORS)], args.out))
    if len(runs) > 1:
        print(plot_compare(runs, args.out))
    print(write_summary(runs, args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
