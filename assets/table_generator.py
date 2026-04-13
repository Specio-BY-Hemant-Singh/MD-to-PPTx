"""
assets/table_generator.py — Renders markdown tables as styled matplotlib PNG images.
"""
from __future__ import annotations

import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

from config import BRAND_COLORS, BACKGROUND_COLOR, FONT_FAMILY, CHART_DPI


def generate_table_image(table, output_path: str) -> str:
    """
    Render *table* (TableData) as a branded PNG table image.
    Returns the output path.
    """
    n_rows = len(table.rows)
    n_cols = len(table.headers)
    fig_h = max(2.0, n_rows * 0.45 + 1.2)
    fig_w = max(8.0, n_cols * 2.2)

    fig, ax = plt.subplots(figsize=(fig_w, fig_h), facecolor=BACKGROUND_COLOR)
    ax.axis("off")

    # Clamp rows to avoid overly tall tables
    display_rows = table.rows[:25]

    tbl = ax.table(
        cellText=display_rows,
        colLabels=table.headers,
        cellLoc="center",
        loc="center",
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(10)
    tbl.scale(1, 1.5)

    # Style header row
    for col in range(n_cols):
        cell = tbl[(0, col)]
        cell.set_facecolor(BRAND_COLORS[0])
        cell.set_text_props(color="white", fontweight="bold",
                            fontfamily=FONT_FAMILY)
        cell.set_edgecolor("white")

    # Alternating row shading
    for row in range(1, len(display_rows) + 1):
        shade = "#F0F4FB" if row % 2 == 0 else "#FFFFFF"
        for col in range(n_cols):
            cell = tbl[(row, col)]
            cell.set_facecolor(shade)
            cell.set_edgecolor("#CCCCCC")
            cell.set_text_props(fontfamily=FONT_FAMILY)

    plt.tight_layout()
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    plt.savefig(output_path, dpi=CHART_DPI, bbox_inches="tight",
                facecolor=BACKGROUND_COLOR)
    plt.close(fig)
    return output_path
