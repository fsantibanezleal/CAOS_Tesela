"""Vector figures with matplotlib. Series are told apart by line style, marker and fill as well as colour; no title
inside a figure (the document's caption names it)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.ticker import ScalarFormatter  # noqa: E402

from .sources import ERA5  # noqa: E402

matplotlib.rcParams.update({"pdf.fonttype": 42, "font.size": 8, "axes.grid": True, "grid.linewidth": 0.3,
                            "grid.alpha": 0.5, "legend.fontsize": 6, "lines.markersize": 4, "lines.linewidth": 1.0})

LINES = ("-", "--", "-.", ":")
MARKERS = ("o", "s", "^", "v", "D", "P", "X", "*", "<", ">", "p", "h", "d", "H", "8", "$\\bowtie$")
FILLS = ("full", "none", "left")


def style(i: int, line: bool = True) -> dict:
    """The style of series ``i``: 48 marker and fill pairs, and another line style beyond each sixteen."""
    colour = plt.get_cmap("tab10")(i % 10)
    return {"linestyle": LINES[(i + i // 16) % 4] if line else "none", "marker": MARKERS[i % 16],
            "fillstyle": FILLS[(i // 16) % 3], "color": colour}


def plain_log_y(ax) -> None:
    """A log rate axis with its ticks printed as plain numbers."""
    ax.set_yscale("log")
    for set_formatter in (ax.yaxis.set_major_formatter, ax.yaxis.set_minor_formatter):
        set_formatter(ScalarFormatter())


def case_label(case: str) -> str:
    return "era5 (measured, not counted)" if case == ERA5 else case


REFERENCE_GREY = "#999999"
PAGE_HEIGHT = 9.0  # inches, no figure is taller than the text of a page


def new(width: float = 6.0, height: float = 4.0, rows: int = 1, cols: int = 1, sharex=False, sharey=False):
    fig, axes = plt.subplots(rows, cols, figsize=(width, height), squeeze=False, layout="constrained", sharex=sharex,
                             sharey=sharey)
    return fig, axes


def legend(ax, **kwargs) -> None:
    if ax.get_legend_handles_labels()[1]:
        ax.legend(**kwargs)


def save(fig, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, format="pdf", metadata={"CreationDate": None})
    plt.close(fig)


def family_panels(src, methods: list[str], cols: int = 2, width: float = 6.5, row_height: float = 2.4):
    """One small panel a method family of ``methods`` on shared axes: ``(figure, {family: axes})``."""
    families = list(dict.fromkeys(src.methods[m]["family"] for m in methods))
    rows = -(-len(families) // cols)
    fig, axes = new(width, min(row_height * rows, PAGE_HEIGHT), rows, cols, sharex=True, sharey=True)
    for ax in axes.flat[len(families):]:
        ax.set_axis_off()
    for ax, family in zip(axes.flat, families):
        ax.set_title(f"{family} methods", fontsize=7)
    return fig, dict(zip(families, axes.flat))


def paired_distribution(ax, groups: list[str], series: list[tuple[str, dict[str, list[float]]]], ylabel: str,
                        xlabel: str, line: float | None = None, group_labels: list[str] | None = None) -> None:
    """Every field as a point, the series side by side within each group, a short line at the median."""
    step = 0.8 / max(1, len(series))
    for i, (label, values) in enumerate(series):
        xs: list[float] = []
        ys: list[float] = []
        for g, group in enumerate(groups):
            own = values.get(group)
            if not own:
                continue
            centre = g + (i - (len(series) - 1) / 2) * step
            spread = np.linspace(-0.35, 0.35, len(own)) * step if len(own) > 1 else np.zeros(1)
            xs += list(centre + spread)
            ys += list(own)
            ax.hlines(float(np.median(own)), centre - 0.4 * step, centre + 0.4 * step, colors="black", linewidth=1.2)
        ax.plot(xs, ys, label=label, **style(i, line=False))
    if line is not None:
        ax.axhline(line, color="black", linestyle="--", linewidth=0.8, label="_limit")
    ax.set_xticks(range(len(groups)), group_labels or [case_label(g) for g in groups], rotation=20, ha="right")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    legend(ax)
