#!/usr/bin/env python3
import argparse
import csv
import os
from collections import defaultdict
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


METHOD_LABELS = {
    "active-gs-gt-depth": "Active-GS GT Depth",
    "active-gs-pred-depth": "Active-GS Pred Depth",
    "random": "Random",
}

METHOD_COLORS = {
    "active-gs-gt-depth": "#1f77b4",
    "active-gs-pred-depth": "#ff7f0e",
    "random": "#2ca02c",
}

METRICS = [
    ("coverage_mean", "coverage", "Coverage"),
    ("cd_mean", "cd", "Chamfer Distance"),
    ("l2_mean", "l2", "Depth L2"),
]


def load_rows(csv_path: Path) -> dict[str, dict[str, list[float]]]:
    data: dict[str, dict[str, list[float]]] = defaultdict(lambda: {"k": []})

    with csv_path.open(newline="") as f:
        reader = csv.DictReader(f)
        required = {"method", "k", "coverage_mean", "cd_mean", "l2_mean"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            missing_str = ", ".join(sorted(missing))
            raise ValueError(f"CSV missing required columns: {missing_str}")

        for row in reader:
            method = row["method"]
            method_data = data[method]
            method_data.setdefault("k", []).append(int(row["k"]))
            for column_name, short_name, _ in METRICS:
                method_data.setdefault(short_name, []).append(float(row[column_name]))
                std_column = f"{short_name}_std"
                if std_column in row and row[std_column] not in ("", None):
                    method_data.setdefault(std_column, []).append(float(row[std_column]))
                else:
                    method_data.setdefault(std_column, []).append(0.0)

    return dict(data)


def plot_metric(ax, data: dict[str, dict[str, list[float]]], metric_key: str, title: str) -> None:
    max_k = max(max(values["k"]) for values in data.values())
    tick_step = 1 if max_k <= 10 else 2

    for method, values in sorted(data.items()):
        std_key = f"{metric_key}_std"
        means = values[metric_key]
        stds = values.get(std_key, [0.0] * len(means))
        lower = [max(0.0, mean - std) for mean, std in zip(means, stds)]
        upper = [mean + std for mean, std in zip(means, stds)]
        color = METHOD_COLORS.get(method)

        ax.plot(
            values["k"],
            means,
            marker="o",
            linewidth=2.2,
            markersize=4.5,
            color=color,
            label=METHOD_LABELS.get(method, method),
        )
        if any(std > 0.0 for std in stds):
            ax.fill_between(values["k"], lower, upper, color=color, alpha=0.16)
    ax.set_title(title)
    ax.set_xlabel("k")
    ax.set_xlim(1, max_k)
    ax.set_xticks(range(1, max_k + 1, tick_step))
    ax.grid(True, linestyle="--", linewidth=0.7, alpha=0.35)


def save_combined_figure(data: dict[str, dict[str, list[float]]], output_path: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8), constrained_layout=True)
    for ax, (_, short_name, title) in zip(axes, METRICS):
        plot_metric(ax, data, short_name, title)
    axes[0].set_ylabel("Value")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.06))
    fig.suptitle("Method Comparison by k", fontsize=14, y=1.08)
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def save_single_metric_figures(data: dict[str, dict[str, list[float]]], output_dir: Path, stem: str) -> list[Path]:
    outputs = []
    for _, short_name, title in METRICS:
        fig, ax = plt.subplots(figsize=(6.4, 4.6), constrained_layout=True)
        plot_metric(ax, data, short_name, title)
        ax.set_ylabel(title)
        ax.legend(frameon=False)
        output_path = output_dir / f"{stem}_{short_name}.png"
        fig.savefig(output_path, dpi=200, bbox_inches="tight")
        plt.close(fig)
        outputs.append(output_path)
    return outputs


def parse_args() -> argparse.Namespace:
    default_csv = Path(__file__).with_name("method_k_summary_replicacad.csv")
    parser = argparse.ArgumentParser(
        description="Plot method-vs-k line charts from a summary CSV generated in baselines/results."
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=default_csv,
        help=f"Input CSV path. Default: {default_csv}",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=default_csv.parent,
        help=f"Directory for output images. Default: {default_csv.parent}",
    )
    parser.add_argument(
        "--stem",
        default="method_k_summary_replicacad",
        help="Output filename stem for generated figures.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    csv_path = args.csv.resolve()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    data = load_rows(csv_path)
    combined_path = output_dir / f"{args.stem}_combined.png"
    single_paths = save_single_metric_figures(data, output_dir, args.stem)
    save_combined_figure(data, combined_path)

    print(f"Loaded CSV: {csv_path}")
    print(f"Saved: {combined_path}")
    for path in single_paths:
        print(f"Saved: {path}")


if __name__ == "__main__":
    main()
