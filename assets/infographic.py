"""
assets/infographic.py — Premium infographic visuals via matplotlib.
Types: process_flow | timeline | comparison | stats_block |
        kpi_row | radial_progress | icon_grid | bullet_bars
All accept a `palette` list to match the slide theme.
Font: Forces Calibri for visual consistency with slide typography.
"""
from __future__ import annotations

import os
import textwrap
from typing import List, Optional, Tuple
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, Circle, FancyArrowPatch
import numpy as np

from config import BRAND_COLORS, BACKGROUND_COLOR, FONT_FAMILY, INFOGRAPHIC_DPI

# ── Font enforcement (Guidelines: max 2 fonts — Calibri family) ───────────────
plt.rcParams.update({
    "font.family":     "sans-serif",
    "font.sans-serif": ["Calibri", "Arial", "DejaVu Sans"],
})

# ── Helpers ────────────────────────────────────────────────────────────────────

def _pal(palette: Optional[List[str]]) -> List[str]:
    return palette if palette else BRAND_COLORS


def _save(fig: plt.Figure, path: str, bg: str = BACKGROUND_COLOR) -> str:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    plt.tight_layout(pad=0.6)
    plt.savefig(path, dpi=INFOGRAPHIC_DPI, bbox_inches="tight",
                facecolor=bg, edgecolor="none")
    plt.close(fig)
    return path


def _wrap(text: str, width: int = 14) -> str:
    return "\n".join(textwrap.wrap(text, width))


def _hex_alpha(hex_col: str, alpha_hex: str = "22") -> str:
    """Append alpha to hex color for fill."""
    return hex_col.rstrip() + alpha_hex


# ── 1. Process Flow ────────────────────────────────────────────────────────────

def generate_process_flow(steps: List[str], output_path: str,
                           title: str = "",
                           palette: Optional[List[str]] = None,
                           bg: str = BACKGROUND_COLOR) -> str:
    """Rounded-rectangle arrow chain — up to 6 steps."""
    pal = _pal(palette)
    steps = steps[:6]
    n = len(steps)
    fig_w = max(9, n * 2.6)
    fig, ax = plt.subplots(figsize=(fig_w, 3.5), facecolor=bg)
    ax.set_xlim(0, fig_w); ax.set_ylim(0, 3.5); ax.axis("off")

    box_w, box_h = 2.1, 1.3
    gap = (fig_w - n * box_w) / (n + 1)
    y_center = 1.75

    for i, step in enumerate(steps):
        x = gap + i * (box_w + gap)
        color = pal[i % len(pal)]
        light = _hex_alpha(color, "28")

        # Drop-shadow effect
        shadow = FancyBboxPatch((x + 0.06, y_center - box_h / 2 - 0.06),
                                box_w, box_h, boxstyle="round,pad=0.1",
                                facecolor="#00000022", edgecolor="none", zorder=1)
        ax.add_patch(shadow)

        rect = FancyBboxPatch((x, y_center - box_h / 2), box_w, box_h,
                               boxstyle="round,pad=0.1",
                               linewidth=2, edgecolor=color,
                               facecolor=light, zorder=2)
        ax.add_patch(rect)

        # Accent top stripe
        stripe = FancyBboxPatch((x, y_center + box_h / 2 - 0.22), box_w, 0.22,
                                 boxstyle="round,pad=0.05",
                                 facecolor=color, edgecolor="none", zorder=3)
        ax.add_patch(stripe)

        # Step number
        circ = Circle((x + 0.28, y_center + box_h / 2 - 0.11), 0.18,
                       color=color, zorder=4)
        ax.add_patch(circ)
        ax.text(x + 0.28, y_center + box_h / 2 - 0.11, str(i + 1),
                ha="center", va="center", fontsize=8.5, fontweight="bold",
                color="white", zorder=5)

        # Label
        ax.text(x + box_w / 2, y_center - 0.05, _wrap(step, 18),
                ha="center", va="center", fontsize=9,
                fontfamily=FONT_FAMILY, color="#1A1A2E",
                multialignment="center", zorder=5)

        # Arrow
        if i < n - 1:
            ax.annotate("", xy=(x + box_w + gap * 0.12, y_center),
                        xytext=(x + box_w + 0.04, y_center),
                        arrowprops=dict(arrowstyle="-|>", color=color,
                                        lw=2.0, mutation_scale=16))

    if title:
        ax.set_title(title, fontsize=13, fontweight="bold",
                     color=pal[0], pad=10, loc="left")

    return _save(fig, output_path, bg)


# ── 2. Timeline ────────────────────────────────────────────────────────────────

def generate_timeline(milestones: List[str], labels: List[str],
                      output_path: str, title: str = "",
                      palette: Optional[List[str]] = None,
                      bg: str = BACKGROUND_COLOR) -> str:
    """Premium horizontal timeline with alternating label placement."""
    pal = _pal(palette)
    milestones = milestones[:8]
    labels = labels[:len(milestones)]
    n = len(milestones)

    fig, ax = plt.subplots(figsize=(max(10, n * 1.7), 3.8), facecolor=bg)
    ax.set_xlim(-0.5, n - 0.5); ax.set_ylim(-1.8, 2.2); ax.axis("off")

    # Timeline spine with gradient-effect
    ax.plot([-0.2, n - 0.8], [0, 0], color=pal[0],
            linewidth=4, zorder=1, solid_capstyle="round")
    # Progress fill
    ax.plot([-0.2, (n - 1) * 0.6], [0, 0], color=pal[2] if len(pal) > 2 else pal[0],
            linewidth=4, zorder=2, alpha=0.5, solid_capstyle="round")

    for i, (ms, lbl) in enumerate(zip(milestones, labels)):
        color = pal[i % len(pal)]
        # Outer ring
        outer = Circle((i, 0), 0.22, color="white", zorder=3,
                        linewidth=2.5, fill=True)
        ax.add_patch(outer)
        inner = Circle((i, 0), 0.16, color=color, zorder=4)
        ax.add_patch(inner)
        ax.text(i, 0, str(i + 1), ha="center", va="center",
                fontsize=7.5, fontweight="bold", color="white", zorder=5)

        # Connector line
        if i % 2 == 0:
            ax.plot([i, i], [0.22, 0.9], color=color, linewidth=1.2,
                    linestyle=":", zorder=2)
            ax.text(i, 1.1, _wrap(ms, 13), ha="center", va="bottom",
                    fontsize=8.5, color="#1A1A2E", fontfamily=FONT_FAMILY,
                    multialignment="center")
            ax.text(i, -0.32, lbl, ha="center", va="top",
                    fontsize=8, color=color, fontweight="bold")
        else:
            ax.plot([i, i], [-0.22, -0.9], color=color, linewidth=1.2,
                    linestyle=":", zorder=2)
            ax.text(i, -1.1, _wrap(ms, 13), ha="center", va="top",
                    fontsize=8.5, color="#1A1A2E", fontfamily=FONT_FAMILY,
                    multialignment="center")
            ax.text(i, 0.32, lbl, ha="center", va="bottom",
                    fontsize=8, color=color, fontweight="bold")

    if title:
        ax.set_title(title, fontsize=13, fontweight="bold",
                     color=pal[0], pad=10, loc="left")

    return _save(fig, output_path, bg)


# ── 3. Comparison Block ────────────────────────────────────────────────────────

def generate_comparison(option_a: str, option_b: str,
                         features: List[Tuple[str, bool, bool]],
                         output_path: str, title: str = "",
                         palette: Optional[List[str]] = None,
                         bg: str = BACKGROUND_COLOR) -> str:
    """Premium two-column comparison with row shading."""
    pal = _pal(palette)
    features = features[:10]
    n = len(features)
    fig_h = max(4.0, n * 0.55 + 1.8)
    fig, ax = plt.subplots(figsize=(10, fig_h), facecolor=bg)
    ax.set_xlim(0, 10); ax.set_ylim(0, fig_h); ax.axis("off")

    col_a_x, col_b_x, feat_x = 2.8, 7.2, 0.3
    header_y = fig_h - 0.85

    # Header pills
    for cx, label, col in [(col_a_x, option_a, pal[0]),
                            (col_b_x, option_b, pal[1 % len(pal)])]:
        pill = FancyBboxPatch((cx - 1.1, header_y - 0.3), 2.2, 0.6,
                               boxstyle="round,pad=0.15",
                               facecolor=col, edgecolor="none", zorder=3)
        ax.add_patch(pill)
        ax.text(cx, header_y, label, ha="center", va="center",
                fontsize=11, fontweight="bold", color="white", zorder=4)

    ax.text(feat_x + 0.5, header_y, "Feature", ha="left", va="center",
            fontsize=11, fontweight="bold", color="#1A1A2E")

    for i, (feat, a_has, b_has) in enumerate(features):
        y = header_y - (i + 1) * 0.58
        shade = "#F0F4FB" if i % 2 == 0 else bg
        row_rect = FancyBboxPatch((0.1, y - 0.25), 9.8, 0.5,
                                   boxstyle="round,pad=0.03",
                                   facecolor=shade, edgecolor="#E8E8E8",
                                   linewidth=0.8)
        ax.add_patch(row_rect)
        ax.text(feat_x, y, feat, ha="left", va="center", fontsize=9.5,
                color="#1A1A2E", fontfamily=FONT_FAMILY)

        for cx, has in [(col_a_x, a_has), (col_b_x, b_has)]:
            icon = "✓" if has else "✗"
            color = "#22C55E" if has else "#EF4444"
            ax.text(cx, y, icon, ha="center", va="center",
                    fontsize=14, color=color, fontweight="bold")

    if title:
        ax.set_title(title, fontsize=13, fontweight="bold",
                     color=pal[0], pad=10, loc="left")

    return _save(fig, output_path, bg)


# ── 4. Stats Block (KPI Cards) ─────────────────────────────────────────────────

def generate_stats_block(stats: List[Tuple[str, str]],
                          output_path: str, title: str = "",
                          palette: Optional[List[str]] = None,
                          bg: str = BACKGROUND_COLOR) -> str:
    """Premium KPI card grid with accent bars and trend indicators."""
    pal = _pal(palette)
    stats = stats[:6]
    n = len(stats)
    cols = min(n, 3)
    rows = (n + cols - 1) // cols
    fig_w = cols * 3.4
    fig_h = rows * 2.4 + (0.9 if title else 0.2)

    fig, axes = plt.subplots(rows, cols, figsize=(fig_w, fig_h), facecolor=bg)
    # Normalize axes shape
    if rows == 1 and cols == 1:
        axes = [[axes]]
    elif rows == 1:
        axes = [list(axes)]
    elif cols == 1:
        axes = [[a] for a in axes]
    else:
        axes = [list(row) for row in axes]

    for idx, (value, label) in enumerate(stats):
        r, c = divmod(idx, cols)
        ax = axes[r][c]
        color = pal[idx % len(pal)]
        ax.set_facecolor(bg)
        ax.set_xlim(0, 1); ax.set_ylim(0, 1)
        ax.axis("off")

        # Card shadow
        shadow = FancyBboxPatch((0.06, 0.04), 0.92, 0.88,
                                 boxstyle="round,pad=0.04",
                                 facecolor="#00000015", edgecolor="none", zorder=1)
        ax.add_patch(shadow)

        # Card body
        card = FancyBboxPatch((0.04, 0.06), 0.92, 0.88,
                               boxstyle="round,pad=0.04",
                               facecolor="white", edgecolor=color,
                               linewidth=2.2, zorder=2)
        ax.add_patch(card)

        # Left color accent bar
        bar = FancyBboxPatch((0.04, 0.06), 0.07, 0.88,
                              boxstyle="square,pad=0",
                              facecolor=color, edgecolor="none", zorder=3)
        ax.add_patch(bar)

        # Value (large)
        ax.text(0.56, 0.60, value, ha="center", va="center",
                fontsize=21, fontweight="bold", color=color,
                fontfamily=FONT_FAMILY, zorder=4)

        # Label
        ax.text(0.56, 0.27, _wrap(label, 20), ha="center", va="center",
                fontsize=9, color="#4B5563", fontfamily=FONT_FAMILY,
                multialignment="center", zorder=4)

        # Sparkline dots (decorative)
        for di, dot_x in enumerate(np.linspace(0.18, 0.92, 5)):
            dot_h = 0.10 + 0.04 * (di % 3)
            ax.plot(dot_x, dot_h, "o", color=color, alpha=0.35,
                    markersize=4, zorder=3)

    # Hide unused cells
    for idx in range(n, rows * cols):
        r, c = divmod(idx, cols)
        axes[r][c].axis("off")

    if title:
        fig.suptitle(title, fontsize=13, fontweight="bold",
                     color=pal[0], y=1.01 if rows > 1 else 1.04)

    plt.subplots_adjust(wspace=0.18, hspace=0.25)
    return _save(fig, output_path, bg)


# ── 5. KPI Row (single row, wide) ─────────────────────────────────────────────

def generate_kpi_row(stats: List[Tuple[str, str, str]],
                     output_path: str, title: str = "",
                     palette: Optional[List[str]] = None,
                     bg: str = BACKGROUND_COLOR) -> str:
    """
    Wide single-row KPI bar.
    stats = [(value, label, trend_arrow)] where trend_arrow ∈ {"↑","↓","→",""}
    Ideal for exec_summary or conclusion slides.
    """
    pal = _pal(palette)
    stats = stats[:5]
    n = len(stats)
    fig, ax = plt.subplots(figsize=(2.8 * n, 2.2), facecolor=bg)
    ax.set_xlim(0, n); ax.set_ylim(0, 2.2); ax.axis("off")

    for i, (value, label, trend) in enumerate(stats):
        color = pal[i % len(pal)]
        x0 = i + 0.1
        # Card
        card = FancyBboxPatch((x0, 0.1), 0.8, 2.0,
                               boxstyle="round,pad=0.08",
                               facecolor=color + "18", edgecolor=color,
                               linewidth=2.0)
        ax.add_patch(card)
        # Top bar
        ax.add_patch(FancyBboxPatch((x0, 2.0), 0.8, 0.1,
                                     boxstyle="round,pad=0.02",
                                     facecolor=color, edgecolor="none"))

        trend_color = {"↑": "#22C55E", "↓": "#EF4444",
                       "→": "#F59E0B", "": color}.get(trend, color)
        ax.text(x0 + 0.62, 1.85, trend, ha="right", va="top",
                fontsize=14, color=trend_color, fontweight="bold")
        ax.text(x0 + 0.40, 1.25, value, ha="center", va="center",
                fontsize=18, fontweight="bold", color=color,
                fontfamily=FONT_FAMILY)
        ax.text(x0 + 0.40, 0.45, _wrap(label, 16), ha="center", va="center",
                fontsize=8.5, color="#374151", fontfamily=FONT_FAMILY,
                multialignment="center")

    if title:
        ax.set_title(title, fontsize=12, fontweight="bold",
                     color=pal[0], pad=8, loc="left")

    return _save(fig, output_path, bg)


# ── 6. Radial Progress ─────────────────────────────────────────────────────────

def generate_radial_progress(metrics: List[Tuple[str, float, str]],
                              output_path: str, title: str = "",
                              palette: Optional[List[str]] = None,
                              bg: str = BACKGROUND_COLOR) -> str:
    """
    Ring progress charts.
    metrics = [(label, pct_0_to_100, value_text), ...]  max 4
    """
    pal = _pal(palette)
    metrics = metrics[:4]
    n = len(metrics)
    fig, axes = plt.subplots(1, n, figsize=(n * 2.6, 2.8), facecolor=bg)
    if n == 1:
        axes = [axes]

    for ax, (label, pct, value_text), color in zip(axes, metrics, pal):
        ax.set_xlim(-1.2, 1.2); ax.set_ylim(-1.2, 1.2)
        ax.set_aspect("equal"); ax.axis("off")
        ax.set_facecolor(bg)

        # Background ring
        theta = np.linspace(0, 2 * np.pi, 200)
        ax.plot(np.cos(theta) * 0.85, np.sin(theta) * 0.85,
                color="#E5E7EB", linewidth=14, solid_capstyle="round")

        # Progress arc
        end_angle = 2 * np.pi * (pct / 100)
        theta_arc = np.linspace(np.pi / 2, np.pi / 2 - end_angle, 200)
        ax.plot(np.cos(theta_arc) * 0.85, np.sin(theta_arc) * 0.85,
                color=color, linewidth=14, solid_capstyle="round", zorder=3)

        # Center text
        ax.text(0, 0.12, value_text, ha="center", va="center",
                fontsize=15, fontweight="bold", color=color,
                fontfamily=FONT_FAMILY)
        ax.text(0, -0.25, f"{pct:.0f}%", ha="center", va="center",
                fontsize=10, color="#6B7280")
        ax.text(0, -0.70, _wrap(label, 14), ha="center", va="center",
                fontsize=8.5, color="#1A1A2E", fontfamily=FONT_FAMILY,
                multialignment="center")

    if title:
        fig.suptitle(title, fontsize=12, fontweight="bold",
                     color=pal[0], y=1.03)

    plt.subplots_adjust(wspace=0.1)
    return _save(fig, output_path, bg)


# ── 7. Bullet Bars (horizontal visual bullets) ─────────────────────────────────

def generate_bullet_bars(items: List[Tuple[str, float]],
                          output_path: str, title: str = "",
                          palette: Optional[List[str]] = None,
                          bg: str = BACKGROUND_COLOR,
                          unit: str = "%") -> str:
    """
    Horizontal bar chart styled as visual bullet list.
    items = [(label, value), ...]  max 8
    """
    pal = _pal(palette)
    items = items[:8]
    n = len(items)
    fig_h = max(2.5, n * 0.52 + 1.0)
    fig, ax = plt.subplots(figsize=(8, fig_h), facecolor=bg)
    ax.set_xlim(0, 1); ax.set_ylim(-0.5, n - 0.5); ax.axis("off")
    ax.set_facecolor(bg)

    vals = [v for _, v in items]
    mx = max(vals) if vals else 1

    for i, (label, val) in enumerate(items):
        y = n - 1 - i
        color = pal[i % len(pal)]
        pct = val / mx

        # Background track
        track = FancyBboxPatch((0.28, y - 0.18), 0.68, 0.36,
                                boxstyle="round,pad=0.02",
                                facecolor="#E5E7EB", edgecolor="none")
        ax.add_patch(track)

        # Fill bar
        fill = FancyBboxPatch((0.28, y - 0.18), 0.68 * pct, 0.36,
                               boxstyle="round,pad=0.02",
                               facecolor=color, edgecolor="none", alpha=0.85)
        ax.add_patch(fill)

        # Label
        ax.text(0.26, y, _wrap(label, 22), ha="right", va="center",
                fontsize=9, color="#1A1A2E", fontfamily=FONT_FAMILY)

        # Value
        ax.text(0.28 + 0.68 * pct + 0.015, y,
                f"{val:.1f}{unit}", ha="left", va="center",
                fontsize=8.5, color=color, fontweight="bold")

    if title:
        ax.set_title(title, fontsize=12, fontweight="bold",
                     color=pal[0], pad=8, loc="left")
        ax.set_position([0.01, 0.02, 0.98, 0.88])

    return _save(fig, output_path, bg)
