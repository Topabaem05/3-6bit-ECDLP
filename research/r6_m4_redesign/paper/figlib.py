"""figlib -- publication figure helpers for the R6 / M4 redesign paper.

Style conventions after figures4papers (Chen Liu), CC BY-NC 4.0
(https://github.com/ChenLiu-1996/figures4papers, skill notes copied under
third_party/figures4papers_skill at commit daa2833f).  This module is an
independent implementation of the documented API (PALETTE, DEFAULT_COLORS,
FigureStyle, apply_publication_style, create_subplots, finalize_figure,
make_grouped_bar, annotate_bars, make_trend, make_heatmap, make_scatter);
no upstream script is copied.

Semantic colour roles used in this paper (see figures/README.md):
  blue   -> judged / proposed design (L-direct) and certification rule S
  green  -> improvement variant (H-direct, fewer CZ)
  red    -> baselines (original package circuit, rule R, L-conj)
  neutral-> background / structure-exposing reference (L-merged), guides

All figures produced with this module show simulation results under an
assumed noise model; nothing was run on quantum hardware.
"""
from __future__ import annotations

import io
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

import matplotlib

if os.environ.get("MPLBACKEND", "").lower() != "agg":
    matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.container import BarContainer  # noqa: E402

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

PALETTE: dict[str, str] = {
    "blue_main": "#0F4D92",
    "blue_secondary": "#3775BA",
    "green_1": "#DDF3DE",
    "green_2": "#AADCA9",
    "green_3": "#8BCF8B",
    "red_1": "#F6CFCB",
    "red_2": "#E9A6A1",
    "red_strong": "#B64342",
    "neutral": "#CFCECE",
    "highlight": "#FFD700",
    "teal": "#42949E",
    "violet": "#9A4D8E",
    # neutral support greys and accent listed in the design notes
    "grey_1": "#767676",
    "grey_2": "#4D4D4D",
    "grey_3": "#272727",
    "magenta": "#EA84DD",
    # extension (this paper): a darker member of the green band, used only
    # for thin lines/markers where green_3 is too light to read on white.
    "green_4": "#3F8F45",
    "blue_light": "#C9DAEE",
}

DEFAULT_COLORS: list[str] = [
    PALETTE["blue_main"],
    PALETTE["green_3"],
    PALETTE["red_strong"],
    PALETTE["teal"],
    PALETTE["violet"],
    PALETTE["neutral"],
]

# Semantic roles used consistently across all figures of this paper.
ROLE: dict[str, str] = {
    "L-direct": PALETTE["blue_main"],
    "L-direct-light": PALETTE["blue_light"],
    "H-direct": PALETTE["green_3"],
    "H-direct-line": PALETTE["green_4"],
    "L-merged": PALETTE["neutral"],
    "L-conj": PALETTE["red_2"],
    "package": PALETTE["red_strong"],
    "rule S": PALETTE["blue_main"],
    "rule R": PALETTE["red_strong"],
    "guide": PALETTE["grey_1"],
    "limit": PALETTE["grey_3"],
}

SIM_CAVEAT = (
    "Simulated panel: exact density-matrix laws under an assumed Heron-r2-class noise model "
    "(no crosstalk, leakage, coherent errors or drift). Live ibm_kingston runs are reported in Section 8.3."
)

_SUPPORTED_FORMATS = {"pdf", "svg", "eps", "png", "jpg", "jpeg", "tif", "tiff"}

# Delivered blind file IDs: the static M4R families ('L' + two digits for targets, 'LK' + one
# digit for KAT copies, 'T' + two digits in campaign v2) plus every ID listed in the delivery
# directories, including the running M4H deliveries (evlib.delivered_file_ids; audit v0.1 m18).
# No figure may show them (they would link files to keys).  Written so the pattern source itself
# does not contain such a token.
import sys as _sys  # noqa: E402
_sys.path.insert(0, str(Path(__file__).resolve().parent))
import evlib as _ev  # noqa: E402

FILE_ID_RE = _ev.id_token_regex(r"L0[1-9]|L1[0]|LK[12]|T0[1-9]|T1[0]")


def figure_text(fig) -> str:
    """All text of a figure, from an in-memory SVG rendered with text kept as text."""
    buf = io.StringIO()
    with matplotlib.rc_context({"svg.fonttype": "none"}):
        fig.savefig(buf, format="svg")
    return re.sub(r"<[^>]+>", " ", buf.getvalue())


def audit_figure_text(fig, pattern: re.Pattern = FILE_ID_RE) -> None:
    """Raise ValueError if any text in the figure matches `pattern`."""
    hits = sorted(set(pattern.findall(figure_text(fig))))
    if hits:
        raise ValueError(f"figure text contains forbidden tokens: {hits}")


# ---------------------------------------------------------------------------
# Style
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FigureStyle:
    font_size: int = 16
    axes_linewidth: float = 2.5
    use_tex: bool = False
    font_family: tuple[str, ...] = ("Arial", "Helvetica", "DejaVu Sans", "sans-serif")
    extra_rc: dict = field(default_factory=dict)


def apply_publication_style(style: FigureStyle | None = None) -> FigureStyle:
    """Set rcParams for the house style; returns the style that was applied."""
    style = style or FigureStyle()
    fs = style.font_size
    lw = style.axes_linewidth
    rc = {
        "font.family": "sans-serif",
        "font.sans-serif": list(style.font_family),
        "font.size": fs,
        "axes.titlesize": fs,
        "axes.labelsize": fs,
        "xtick.labelsize": fs - 2,
        "ytick.labelsize": fs - 2,
        "legend.fontsize": fs - 2,
        "legend.frameon": False,
        "axes.spines.right": False,
        "axes.spines.top": False,
        "axes.linewidth": lw,
        "xtick.major.width": lw * 0.8,
        "ytick.major.width": lw * 0.8,
        "xtick.minor.width": lw * 0.5,
        "ytick.minor.width": lw * 0.5,
        "xtick.major.size": 2.5 * lw,
        "ytick.major.size": 2.5 * lw,
        "xtick.minor.size": 1.5 * lw,
        "ytick.minor.size": 1.5 * lw,
        "lines.linewidth": 2.5,
        "lines.markersize": 7,
        "axes.grid": False,
        "text.usetex": bool(style.use_tex),
        "mathtext.fontset": "custom",
        "mathtext.rm": style.font_family[0],
        "mathtext.it": f"{style.font_family[0]}:italic",
        "mathtext.bf": f"{style.font_family[0]}:bold",
        "mathtext.fallback": "stixsans",
        "mathtext.cal": f"{style.font_family[0]}:italic",
        "mathtext.sf": style.font_family[0],
        "mathtext.tt": "DejaVu Sans Mono",
        "svg.fonttype": "none",
        "svg.hashsalt": "figlib-r6",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "savefig.dpi": 300,
        "figure.dpi": 100,
        "axes.unicode_minus": True,
        "hatch.linewidth": 1.0,
    }
    rc.update(style.extra_rc)
    matplotlib.rcParams.update(rc)
    return style


def create_subplots(nrows: int = 1, ncols: int = 1, figsize=None, **kwargs):
    """Return (fig, axes) with axes flattened to a 1-D numpy array."""
    if nrows < 1 or ncols < 1:
        raise ValueError("nrows and ncols must be >= 1")
    fig, axes = plt.subplots(nrows, ncols, figsize=figsize, squeeze=False, **kwargs)
    return fig, np.asarray(axes).ravel()


def add_caveat(fig, text: str = SIM_CAVEAT, y: float = 0.0, fontsize: float | None = None,
               color: str | None = None, x: float = 0.01):
    """Print the simulation-only caveat as a footer line inside the figure."""
    fs = fontsize or max(8.0, matplotlib.rcParams["font.size"] * 0.62)
    return fig.text(x, y, text, ha="left", va="bottom", fontsize=fs, style="italic",
                    color=color or PALETTE["grey_2"])


def finalize_figure(fig, out_path, formats: Sequence[str] | None = None, dpi: int = 300,
                    close: bool = True, pad: float = 0.05, tight_layout: bool = False,
                    tight_pad: float = 1.0, audit: bool = True, **kwargs) -> list[Path]:
    """Save `fig` to one or more formats; returns the list of written paths.

    If `formats` is None the suffix of `out_path` is used, otherwise
    pdf/svg/eps.  Parent directories are created.  Metadata dates are removed
    so repeated builds give stable files.  With audit=True (default) the figure
    text is scanned for blind file-ID tokens before anything is written.
    """
    out = Path(out_path)
    if formats is None:
        formats = [out.suffix.lstrip(".")] if out.suffix else ["pdf", "svg", "eps"]
    formats = [f.lower().lstrip(".") for f in formats]
    bad = [f for f in formats if f not in _SUPPORTED_FORMATS]
    if bad:
        raise ValueError(f"unsupported formats: {bad}")
    stem = out.with_suffix("") if out.suffix.lstrip(".").lower() in _SUPPORTED_FORMATS else out
    stem.parent.mkdir(parents=True, exist_ok=True)
    if tight_layout:
        fig.tight_layout(pad=tight_pad)
    if audit:
        audit_figure_text(fig)
    written: list[Path] = []
    for fmt in formats:
        p = stem.with_suffix("." + fmt)
        meta = None
        if fmt == "pdf":
            meta = {"Creator": "figlib (matplotlib)", "Producer": None, "CreationDate": None,
                    "ModDate": None}
        elif fmt == "png":
            meta = {"Software": None}
        elif fmt == "svg":
            meta = {"Date": None, "Creator": "figlib (matplotlib)"}
        fig.savefig(p, format=fmt, dpi=dpi, bbox_inches="tight", pad_inches=pad,
                    metadata=meta, facecolor="white", **kwargs)
        written.append(p)
    if close:
        plt.close(fig)
    return written


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

def _as_1d(x, name: str) -> np.ndarray:
    a = np.asarray(x, dtype=float)
    if a.ndim != 1:
        raise ValueError(f"{name} must be 1-D, got shape {a.shape}")
    return a


def _as_2d(x, name: str) -> np.ndarray:
    a = np.asarray(x, dtype=float)
    if a.ndim != 2:
        raise ValueError(f"{name} must be 2-D, got shape {a.shape}")
    return a


# ---------------------------------------------------------------------------
# Plot helpers
# ---------------------------------------------------------------------------

def make_grouped_bar(ax, categories: Sequence[str], series, labels: Sequence[str],
                     ylabel: str = "Value", colors=None, annotate: bool = False,
                     hatches: Sequence[str | None] | None = None, width: float = 0.8,
                     edgecolor: str = "black", linewidth: float = 1.5,
                     yerr=None, fmt: str = "{:.2f}", annotate_fontsize: float = 10,
                     annotate_rotation: float = 0, capsize: float = 3,
                     return_all: bool = False):
    """Grouped bars: one group per category, one bar per series.

    `series` is a list of arrays (one per series), each of len(categories).
    `yerr` (optional) is a list of (2, K) arrays of lower/upper error sizes.
    Returns the last BarContainer (or all containers if return_all=True).
    """
    data = _as_2d(series, "series")
    k = len(categories)
    if data.shape[1] != k:
        raise ValueError(f"len(categories)={k} must equal series width {data.shape[1]}")
    if len(labels) != data.shape[0]:
        raise ValueError("one label per series is required")
    colors = list(colors) if colors is not None else DEFAULT_COLORS
    n = data.shape[0]
    x = np.arange(k, dtype=float)
    bw = width / n
    containers = []
    for i in range(n):
        off = (i - (n - 1) / 2.0) * bw
        err = None if yerr is None or yerr[i] is None else np.asarray(yerr[i], dtype=float)
        bars = ax.bar(x + off, data[i], bw, label=labels[i], color=colors[i % len(colors)],
                      edgecolor=edgecolor, linewidth=linewidth,
                      hatch=(hatches[i] if hatches else None),
                      yerr=err, capsize=capsize if err is not None else 0,
                      error_kw={"elinewidth": 1.2, "ecolor": PALETTE["grey_3"]})
        containers.append(bars)
        if annotate:
            annotate_bars(ax, bars, fmt=fmt, fontsize=annotate_fontsize,
                          rotation=annotate_rotation)
    ax.set_xticks(x)
    ax.set_xticklabels(categories)
    if ylabel:
        ax.set_ylabel(ylabel)
    return containers if return_all else containers[-1]


def annotate_bars(ax, bars: BarContainer, fmt: str = "{:.2f}", fontsize: float = 10,
                  padding: float = 3, rotation: float = 0, labels: Sequence[str] | None = None,
                  color: str | None = None):
    """Write each bar's value (or the given labels) just above the bar."""
    out = []
    for i, rect in enumerate(bars):
        h = rect.get_height()
        txt = labels[i] if labels is not None else fmt.format(h)
        out.append(ax.annotate(txt, (rect.get_x() + rect.get_width() / 2.0, h),
                               xytext=(0, padding), textcoords="offset points",
                               ha="center", va="bottom", fontsize=fontsize, rotation=rotation,
                               color=color or PALETTE["grey_3"]))
    return out


def make_trend(ax, x, y_series, labels: Sequence[str], colors=None, ylabel: str | None = None,
               xlabel: str | None = None, show_shadow: bool = True, bands=None,
               linestyles: Sequence[str] | None = None, markers: Sequence[str | None] | None = None,
               linewidth: float = 2.5, band_alpha: float = 0.18, markersize: float = 6,
               zorder: float = 3):
    """Several lines over a shared x with optional fill_between bands.

    `bands` is a list (one per series) of (lower, upper) arrays or None.
    Bands are drawn only when show_shadow is True.
    """
    xa = _as_1d(x, "x")
    colors = list(colors) if colors is not None else DEFAULT_COLORS
    if len(y_series) != len(labels):
        raise ValueError("one label per series is required")
    lines = []
    for i, y in enumerate(y_series):
        ya = _as_1d(y, f"y_series[{i}]")
        if ya.shape != xa.shape:
            raise ValueError(f"y_series[{i}] length {ya.size} != len(x) {xa.size}")
        c = colors[i % len(colors)]
        if show_shadow and bands is not None and bands[i] is not None:
            lo, hi = (_as_1d(b, "band") for b in bands[i])
            if lo.shape != xa.shape or hi.shape != xa.shape:
                raise ValueError("band arrays must match x")
            ax.fill_between(xa, lo, hi, color=c, alpha=band_alpha, linewidth=0, zorder=zorder - 1)
        ls = linestyles[i] if linestyles else "-"
        mk = markers[i] if markers else None
        (ln,) = ax.plot(xa, ya, ls, color=c, label=labels[i], linewidth=linewidth, marker=mk,
                        markersize=markersize, zorder=zorder)
        lines.append(ln)
    if xlabel:
        ax.set_xlabel(xlabel)
    if ylabel:
        ax.set_ylabel(ylabel)
    return lines


def make_heatmap(ax, matrix, x_labels=None, y_labels=None, cmap: str = "magma",
                 cbar_label: str | None = None, annotate: bool = False, fmt: str = "{:.2f}",
                 vmin=None, vmax=None, annotate_fontsize: float = 9):
    """2-D heatmap with optional tick labels, colour bar and cell values."""
    m = _as_2d(matrix, "matrix")
    im = ax.imshow(m, cmap=cmap, aspect="auto", vmin=vmin, vmax=vmax, interpolation="nearest")
    if x_labels is not None:
        if len(x_labels) != m.shape[1]:
            raise ValueError("x_labels length must equal the number of columns")
        ax.set_xticks(range(m.shape[1]))
        ax.set_xticklabels(x_labels)
    if y_labels is not None:
        if len(y_labels) != m.shape[0]:
            raise ValueError("y_labels length must equal the number of rows")
        ax.set_yticks(range(m.shape[0]))
        ax.set_yticklabels(y_labels)
    cb = ax.figure.colorbar(im, ax=ax)
    if cbar_label:
        cb.set_label(cbar_label)
    if annotate:
        lo, hi = np.nanmin(m), np.nanmax(m)
        for (i, j), v in np.ndenumerate(m):
            frac = 0.5 if hi == lo else (v - lo) / (hi - lo)
            ax.text(j, i, fmt.format(v), ha="center", va="center", fontsize=annotate_fontsize,
                    color="white" if frac < 0.5 else "black")
    return im, cb


def make_scatter(ax, x, y, label: str | None = None, color: str | None = None,
                 size: float = 50, alpha: float = 0.7, marker: str = "o",
                 edgecolor: str | None = "none", zorder: float = 3, **kwargs):
    """Single-series scatter; x and y must be equal-length 1-D arrays."""
    xa, ya = _as_1d(x, "x"), _as_1d(y, "y")
    if xa.shape != ya.shape:
        raise ValueError("x and y must have the same length")
    return ax.scatter(xa, ya, s=size, c=color or DEFAULT_COLORS[0], alpha=alpha, label=label,
                      marker=marker, edgecolors=edgecolor, zorder=zorder, **kwargs)


# ---------------------------------------------------------------------------
# Small statistics helpers (computed from evidence counts inside scripts)
# ---------------------------------------------------------------------------

def wilson_interval(k: float, n: float, z: float = 1.959963984540054) -> tuple[float, float]:
    """Two-sided Wilson score interval for a binomial proportion k/n."""
    if n <= 0:
        raise ValueError("n must be positive")
    p = k / n
    den = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def panel_label(ax, text: str, x: float = -0.12, y: float = 1.04, fontsize: float | None = None):
    """Bold panel tag such as '(a)' at the top-left corner of an axis."""
    return ax.text(x, y, text, transform=ax.transAxes, ha="left", va="bottom",
                   fontsize=fontsize or matplotlib.rcParams["font.size"] + 1, fontweight="bold")


def fmt_int(n: float) -> str:
    """Thousands separator formatting for integer-like values."""
    return f"{int(round(n)):,}"


__all__ = [
    "PALETTE", "DEFAULT_COLORS", "ROLE", "SIM_CAVEAT", "FILE_ID_RE", "figure_text", "audit_figure_text",
    "FigureStyle", "apply_publication_style",
    "create_subplots", "finalize_figure", "add_caveat", "make_grouped_bar", "annotate_bars",
    "make_trend", "make_heatmap", "make_scatter", "wilson_interval", "panel_label", "fmt_int",
]
