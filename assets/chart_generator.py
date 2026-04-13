"""
assets/chart_generator.py — Premium theme-aware charts via matplotlib.
Supports: bar, horizontal_bar, pie, donut, line, area, waterfall, sparkline, treemap_tile.
All charts accept an optional `palette` list to match the slide theme.

Font: Forces Calibri (matching slide typography, Guidelines: max 2 fonts).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Optional
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import numpy as np

from config import BRAND_COLORS, BACKGROUND_COLOR, FONT_FAMILY, CHART_DPI, CHART_SIZE

# ── Global typography and style enforcement (Guidelines: max 2 fonts) ─────────
_FONT = "Calibri"
plt.rcParams.update({
    "font.family":       "sans-serif",
    "font.sans-serif":   [_FONT, "Arial", "DejaVu Sans"],
    "axes.spines.top":   False,
    "axes.spines.right": False,
    "axes.grid":         True,
    "grid.alpha":        0.25,
    "grid.linewidth":    0.6,
    "axes.axisbelow":    True,
    "figure.dpi":        CHART_DPI,
})


# ── Data model ────────────────────────────────────────────────────────────────

@dataclass
class ChartData:
    labels: List[str]
    values: List[float]
    series_name: str = "Value"
    x_label: str = ""
    y_label: str = ""
    title: str = ""
    subtitle: str = ""
    second_series: Optional[List[float]] = None
    second_series_name: str = ""
    unit: str = ""                    # e.g. "$", "%", "M"
    palette: List[str] = field(default_factory=list)


def _pal(data: ChartData) -> List[str]:
    """Get effective palette: data.palette overrides global BRAND_COLORS."""
    return data.palette if data.palette else BRAND_COLORS


# ── Style helpers ─────────────────────────────────────────────────────────────

def _apply_style(bg: str = BACKGROUND_COLOR, palette: Optional[List[str]] = None) -> None:
    c = (palette or BRAND_COLORS)[0]
    plt.rcParams.update({
        "font.family":       FONT_FAMILY,
        "font.size":         11,
        "axes.spines.top":   False,
        "axes.spines.right": False,
        "axes.spines.left":  True,
        "axes.spines.bottom":True,
        "axes.grid":         True,
        "grid.alpha":        0.18,
        "grid.linewidth":    0.6,
        "grid.color":        "#CCCCCC",
        "figure.facecolor":  bg,
        "axes.facecolor":    bg,
        "axes.labelcolor":   "#333333",
        "xtick.color":       "#555555",
        "ytick.color":       "#555555",
    })


def _title_block(ax, data: ChartData, pal: List[str]) -> None:
    if data.title:
        ax.set_title(data.title, fontsize=13, fontweight="bold",
                     color=pal[0], pad=10, loc="left")
    if data.subtitle:
        ax.text(0.0, 1.01, data.subtitle, transform=ax.transAxes,
                fontsize=9, color="#666666", va="bottom")


def _format_val(v: float, unit: str) -> str:
    if abs(v) >= 1_000_000:
        return f"{v/1_000_000:.1f}M{unit}"
    if abs(v) >= 1_000:
        return f"{v/1_000:.1f}K{unit}"
    return f"{v:,.1f}{unit}".rstrip("0").rstrip(".")


# ── Chart implementations ─────────────────────────────────────────────────────

def _bar_chart(ax: plt.Axes, data: ChartData) -> None:
    pal = _pal(data)
    x = np.arange(len(data.labels))
    width = 0.36 if data.second_series else 0.52

    # Gradient-effect via stacked thin bars
    bars = ax.bar(x - (width / 2 if data.second_series else 0),
                  data.values, width, color=pal[0],
                  edgecolor="white", linewidth=0.7, alpha=0.92,
                  label=data.series_name, zorder=3)
    # Highlight top bar
    if data.values:
        top_i = int(np.argmax(data.values))
        bars[top_i].set_color(pal[2] if len(pal) > 2 else pal[0])

    if data.second_series:
        ax.bar(x + width / 2, data.second_series, width,
               color=pal[1 % len(pal)], edgecolor="white",
               linewidth=0.7, alpha=0.88, label=data.second_series_name, zorder=3)
        ax.legend(fontsize=9, framealpha=0.5)

    ax.set_xticks(x)
    ax.set_xticklabels(data.labels, rotation=25, ha="right", fontsize=9.5)
    ax.set_ylabel(data.y_label or data.unit, fontsize=10)

    mx = max(data.values) if data.values else 1
    for bar in bars:
        h = bar.get_height()
        if h > 0:
            ax.text(bar.get_x() + bar.get_width() / 2, h + mx * 0.02,
                    _format_val(h, data.unit), ha="center", va="bottom",
                    fontsize=8.5, color=pal[0], fontweight="bold")

    _title_block(ax, data, pal)


def _horizontal_bar_chart(ax: plt.Axes, data: ChartData) -> None:
    pal = _pal(data)
    y_pos = np.arange(len(data.labels))
    vals = data.values

    colors = [pal[i % len(pal)] for i in range(len(vals))]
    bars = ax.barh(y_pos, vals, color=colors, edgecolor="white",
                   linewidth=0.7, alpha=0.9, zorder=3)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(data.labels, fontsize=10)
    ax.set_xlabel(data.x_label or data.series_name, fontsize=10)
    ax.invert_yaxis()

    mx = max(vals) if vals else 1
    for bar, v in zip(bars, vals):
        ax.text(v + mx * 0.01, bar.get_y() + bar.get_height() / 2,
                _format_val(v, data.unit), va="center", fontsize=8.5,
                color=pal[0], fontweight="bold")

    # Light baseline
    ax.axvline(0, color="#CCCCCC", linewidth=0.8)
    _title_block(ax, data, pal)


def _pie_chart(ax: plt.Axes, data: ChartData) -> None:
    pal = _pal(data)
    colors = [pal[i % len(pal)] for i in range(len(data.labels[:6]))]
    wedges, texts, autotexts = ax.pie(
        data.values[:6], labels=data.labels[:6],
        colors=colors, autopct="%1.1f%%", startangle=140,
        wedgeprops={"edgecolor": "white", "linewidth": 2.0},
        pctdistance=0.8,
    )
    for t in texts:
        t.set_fontsize(10)
    for at in autotexts:
        at.set_fontsize(9); at.set_color("white"); at.set_fontweight("bold")
    _title_block(ax, data, pal)


def _donut_chart(ax: plt.Axes, data: ChartData) -> None:
    """Donut with center total label."""
    pal = _pal(data)
    colors = [pal[i % len(pal)] for i in range(len(data.labels[:6]))]
    wedges, texts, autotexts = ax.pie(
        data.values[:6], labels=None,
        colors=colors, autopct="%1.0f%%", startangle=90,
        wedgeprops={"edgecolor": "white", "linewidth": 2.5, "width": 0.55},
        pctdistance=0.75,
    )
    for at in autotexts:
        at.set_fontsize(9); at.set_color("white"); at.set_fontweight("bold")

    # Center text
    total = sum(data.values)
    ax.text(0, 0, _format_val(total, data.unit), ha="center", va="center",
            fontsize=16, fontweight="bold", color=pal[0])
    ax.text(0, -0.22, "Total", ha="center", va="center",
            fontsize=9, color="#666666")

    # Legend
    ax.legend(wedges, data.labels[:6], loc="lower right",
              fontsize=8.5, framealpha=0.4)
    _title_block(ax, data, pal)


def _line_chart(ax: plt.Axes, data: ChartData) -> None:
    pal = _pal(data)
    x = np.arange(len(data.labels))
    ax.plot(x, data.values, marker="o", color=pal[0], linewidth=2.5,
            markersize=6, label=data.series_name, zorder=4)
    ax.fill_between(x, data.values, alpha=0.12, color=pal[0])

    if data.second_series:
        ax.plot(x, data.second_series, marker="s", color=pal[1 % len(pal)],
                linewidth=2.5, markersize=6, label=data.second_series_name,
                linestyle="--", zorder=4)
        ax.legend(fontsize=9, framealpha=0.5)

    ax.set_xticks(x)
    ax.set_xticklabels(data.labels, rotation=25, ha="right", fontsize=9.5)
    ax.set_ylabel(data.y_label or data.unit, fontsize=10)

    # Data labels on key points (first, last, max)
    key_pts = {0, len(data.values) - 1}
    if data.values:
        key_pts.add(int(np.argmax(data.values)))
    for i in key_pts:
        if i < len(data.values):
            ax.annotate(_format_val(data.values[i], data.unit),
                        xy=(i, data.values[i]),
                        xytext=(0, 10), textcoords="offset points",
                        ha="center", fontsize=8.5, color=pal[0],
                        fontweight="bold",
                        arrowprops=dict(arrowstyle="-", color=pal[0], lw=0.8))

    _title_block(ax, data, pal)


def _area_chart(ax: plt.Axes, data: ChartData) -> None:
    pal = _pal(data)
    x = np.arange(len(data.labels))
    ax.fill_between(x, data.values, alpha=0.38, color=pal[0])
    ax.plot(x, data.values, color=pal[0], linewidth=2.5, label=data.series_name)

    if data.second_series:
        ax.fill_between(x, data.second_series, alpha=0.28, color=pal[1 % len(pal)])
        ax.plot(x, data.second_series, color=pal[1 % len(pal)], linewidth=2.5,
                label=data.second_series_name, linestyle="--")
        ax.legend(fontsize=9, framealpha=0.5)

    ax.set_xticks(x)
    ax.set_xticklabels(data.labels, rotation=25, ha="right", fontsize=9.5)
    ax.set_ylabel(data.y_label or data.unit, fontsize=10)
    _title_block(ax, data, pal)


def _waterfall_chart(ax: plt.Axes, data: ChartData) -> None:
    """Waterfall: running total bars with up/down color coding."""
    pal = _pal(data)
    vals = data.values
    n = len(vals)
    running = 0.0
    bottoms = []
    for v in vals:
        bottoms.append(running)
        running += v

    pos_color = pal[2] if len(pal) > 2 else "#22C55E"
    neg_color = pal[3] if len(pal) > 3 else "#EF4444"

    x = np.arange(n)
    for i, (bot, v) in enumerate(zip(bottoms, vals)):
        color = pos_color if v >= 0 else neg_color
        ax.bar(i, v, bottom=bot, color=color, alpha=0.88,
               edgecolor="white", linewidth=0.8, width=0.6, zorder=3)
        ax.text(i, bot + v + max(abs(v) for v in vals) * 0.02,
                _format_val(v, data.unit), ha="center", va="bottom",
                fontsize=8.5, color=color, fontweight="bold")

    # Connector lines
    for i in range(n - 1):
        y = bottoms[i] + vals[i]
        ax.plot([i + 0.3, i + 0.7], [y, y], color="#999999",
                linewidth=0.8, linestyle="--")

    ax.set_xticks(x)
    ax.set_xticklabels(data.labels, rotation=25, ha="right", fontsize=9.5)
    ax.axhline(0, color="#888888", linewidth=0.8, linestyle="-")
    _title_block(ax, data, pal)


def _sparkline(ax: plt.Axes, data: ChartData) -> None:
    """Minimal sparkline for inline use."""
    pal = _pal(data)
    x = np.arange(len(data.values))
    ax.plot(x, data.values, color=pal[0], linewidth=2.5)
    ax.fill_between(x, data.values, alpha=0.2, color=pal[0])
    ax.axis("off")
    # End‐point annotation
    if data.values:
        ax.annotate(_format_val(data.values[-1], data.unit),
                    xy=(x[-1], data.values[-1]),
                    xytext=(-5, 8), textcoords="offset points",
                    ha="right", fontsize=11, color=pal[0], fontweight="bold")


def _treemap_tile(ax: plt.Axes, data: ChartData) -> None:
    """Proportional rectangle tiles (simplified treemap)."""
    pal = _pal(data)
    total = sum(data.values) or 1
    fracs = [v / total for v in data.values[:8]]
    labels = data.labels[:8]

    # Simple row layout
    cols = 4
    rows_n = (len(fracs) + cols - 1) // cols
    for i, (frac, label) in enumerate(zip(fracs, labels)):
        r, c = divmod(i, cols)
        w = frac * cols
        x0 = c * (1.0 / cols)
        y0 = 1.0 - (r + 1) * (1.0 / rows_n)
        color = pal[i % len(pal)]
        rect = FancyBboxPatch((x0 + 0.01, y0 + 0.01),
                               min(w / cols - 0.02, 1.0 / cols - 0.02),
                               1.0 / rows_n - 0.02,
                               boxstyle="round,pad=0.01",
                               facecolor=color, edgecolor="white",
                               linewidth=1.5, alpha=0.9, transform=ax.transAxes,
                               clip_on=False, zorder=3)
        ax.add_patch(rect)
        ax.text(x0 + 0.5 / cols, y0 + 0.5 / rows_n,
                f"{label}\n{frac*100:.0f}%",
                ha="center", va="center", fontsize=8.5, color="white",
                fontweight="bold", transform=ax.transAxes)

    ax.axis("off")
    _title_block(ax, data, pal)


_CHART_FUNCS = {
    "bar":            _bar_chart,
    "horizontal_bar": _horizontal_bar_chart,
    "pie":            _pie_chart,
    "donut":          _donut_chart,
    "line":           _line_chart,
    "area":           _area_chart,
    "waterfall":      _waterfall_chart,
    "sparkline":      _sparkline,
    "treemap":        _treemap_tile,
}


# ── Public API ────────────────────────────────────────────────────────────────

def generate_chart(chart_type: str, data: ChartData, output_path: str,
                   size: tuple = CHART_SIZE,
                   bg_color: str = BACKGROUND_COLOR) -> str:
    """Render and save a chart. Returns output_path."""
    _apply_style(bg_color, data.palette or None)
    fig, ax = plt.subplots(figsize=size, facecolor=bg_color)
    ax.set_facecolor(bg_color)

    func = _CHART_FUNCS.get(chart_type, _bar_chart)
    func(ax, data)

    plt.tight_layout(pad=1.2)
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    plt.savefig(output_path, dpi=CHART_DPI, bbox_inches="tight",
                facecolor=bg_color, edgecolor="none")
    plt.close(fig)
    return output_path


def generate_mini_chart(chart_type: str, data: ChartData,
                        output_path: str, bg_color: str = BACKGROUND_COLOR) -> str:
    """Compact chart (5x3") for embedding beside bullet text."""
    return generate_chart(chart_type, data, output_path,
                          size=(5.0, 3.0), bg_color=bg_color)


def chart_data_from_table(table, palette: Optional[List[str]] = None) -> ChartData:
    """Convert TableData → ChartData using col[0] as labels, col[1] as values."""
    labels, values = [], []
    for row in table.rows:
        if len(row) >= 2:
            labels.append(str(row[0]))
            raw = str(row[1]).replace(",", "").replace("%", "").replace("$", "").strip()
            try:
                values.append(float(raw))
            except ValueError:
                values.append(0.0)
    cd = ChartData(
        labels=labels or ["No Data"],
        values=values or [0.0],
        series_name=table.headers[1] if len(table.headers) > 1 else "Value",
        x_label=table.headers[0] if table.headers else "",
        title=table.title,
    )
    if palette:
        cd.palette = palette
    return cd


def extract_chart_data_from_text(text: str, title: str = "",
                                  palette: Optional[List[str]] = None) -> Optional[ChartData]:
    """
    Heuristic extractor: finds 'Label: number' or '| Label | value |' patterns
    in raw markdown/text and builds a ChartData. Returns None if < 2 pairs found.
    """
    import re
    pairs = []

    # Pattern 1: table rows  | label | value |
    for m in re.finditer(r'\|\s*([^|]+?)\s*\|\s*([\d,.%$€£¥]+)\s*\|', text):
        label, raw = m.group(1).strip(), m.group(2).strip()
        val = float(re.sub(r'[^\d.]', '', raw) or "0")
        if label and val > 0:
            pairs.append((label[:30], val))

    # Pattern 2: "Label: $X.XB" or "Label — X%"
    if not pairs:
        for m in re.finditer(
            r'([A-Z][^:\n]{3,40})[:–—]\s*\$?([\d,.]+)\s*([BMKbmk%]?)',
            text
        ):
            label, raw, suffix = m.group(1).strip(), m.group(2), m.group(3).upper()
            val = float(raw.replace(",", "") or "0")
            mult = {"B": 1e9, "M": 1e6, "K": 1e3}.get(suffix, 1)
            pairs.append((label[:30], val * mult))

    if len(pairs) < 2:
        return None

    labels = [p[0] for p in pairs[:8]]
    values = [p[1] for p in pairs[:8]]
    cd = ChartData(labels=labels, values=values, title=title)
    if palette:
        cd.palette = palette
    return cd
