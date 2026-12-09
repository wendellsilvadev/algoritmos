"""Gera as curvas comparativas a partir do CSV do benchmark."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator

from .benchmark import DEFAULT_OUTPUT


def integer_label(value: float, _position: int) -> str:
    return f"{value:,.0f}".replace(",", ".").replace("-", "−")


def plot_curve(rows: list[dict], x_field: str, label: str, target: Path) -> None:
    x_values = [int(row[x_field]) for row in rows]
    naive = [int(row["naive_search"]) for row in rows]
    kmp = [int(row["kmp_search"]) for row in rows]
    differences = [kmp_count - naive_count for naive_count, kmp_count in zip(naive, kmp)]

    figure, (counts, delta) = plt.subplots(
        2, 1, sharex=True, figsize=(8.6, 4.25), height_ratios=[2, 1], layout="constrained",
    )
    counts.plot(x_values, naive, "o-", color="#a84723", markerfacecolor="white", label="Ingênuo")
    counts.plot(x_values, kmp, "s--", color="#12545d", markersize=4, label="KMP")
    counts.set_ylabel("Comparações na busca")
    counts.legend(loc="best", ncols=2, frameon=False)

    delta.axhline(0, color="#849197", linewidth=0.85)
    delta.plot(x_values, differences, "o-", color="#12545d", markersize=4)
    delta.set_ylabel("KMP − ingênuo")
    delta.set_xlabel(label)
    delta.set_xticks(x_values)
    if x_field == "characters":
        delta.xaxis.set_major_formatter(
            FuncFormatter(lambda value, _: f"{value / 1_000_000:.2f}".replace(".", ","))
        )
    else:
        delta.xaxis.set_major_formatter(FuncFormatter(integer_label))
    for axis in (counts, delta):
        axis.grid(axis="y", color="#e2e9e9", linewidth=0.8)
        axis.set_axisbelow(True)
        axis.spines[["top", "right"]].set_visible(False)
        axis.spines[["left", "bottom"]].set_color("#9aa8a9")
        axis.tick_params(labelsize=9, colors="#213840")
        axis.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
        axis.yaxis.set_major_formatter(FuncFormatter(integer_label))

    figure.savefig(target, dpi=240)
    plt.close(figure)


def generate_plots(directory: Path) -> None:
    with (directory / "comparacoes.csv").open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    plot_curve([row for row in rows if row["series"] == "N"], "characters",
               "N · tamanho do corpus em milhões de caracteres", directory / "curva_N.png")
    plot_curve([row for row in rows if row["series"] == "m"], "m",
               "m · comprimento do padrão em caracteres", directory / "curva_m.png")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="diretório dos CSVs e gráficos")
    args = parser.parse_args()
    generate_plots(args.output)
    print(f"Gráficos em {args.output}.")


if __name__ == "__main__":
    main()
