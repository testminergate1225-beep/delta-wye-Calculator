"""Export utilities for TXT, CSV, and multi-page PDF engineering reports."""

from __future__ import annotations

import csv
import datetime
from typing import List, Optional, Sequence, Tuple

from .. import __app_name__, __author__, __version__


def export_text_report(filepath: str, title: str, body_text: str) -> None:
    """Save a formatted plain-text engineering calculation sheet."""
    header = (
        f"{__app_name__} v{__version__}  —  by {__author__}\n"
        f"Report   : {title}\n"
        f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        + "=" * 74
        + "\n\n"
    )
    with open(filepath, "w", encoding="utf-8") as fh:
        fh.write(header + body_text.strip() + "\n")


def export_csv_report(
    filepath: str,
    sections: Sequence[Tuple[str, Sequence[Tuple[str, str, str]]]],
) -> None:
    """Export one or more named calculation summary tables to CSV."""
    with open(filepath, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow([__app_name__, f"v{__version__}", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
        writer.writerow([])
        for section_name, rows in sections:
            writer.writerow([f"=== {section_name} ===", "", ""])
            writer.writerow(["Parameter", "Primary Value", "Secondary / Notes"])
            for row in rows:
                padded = list(row) + [""] * max(0, 3 - len(row))
                writer.writerow(padded[:3])
            writer.writerow([])


def export_pdf_report(
    filepath: str,
    report_title: str,
    summary_rows: Sequence[Tuple[str, str, str]],
    steps_text: str,
    figures: Optional[Sequence] = None,
) -> None:
    """Export a clean multi-page PDF engineering report using Matplotlib PdfPages.

    Page 1+: Title header + Summary Table + Step-by-step derivation text.
    Additional pages: Any supplied Matplotlib Figure objects (rendered at high DPI).
    """
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.figure import Figure

    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with PdfPages(filepath) as pdf:
        # Page 1: Header + Summary Table + Start of Steps
        fig = Figure(figsize=(8.27, 11.69), dpi=150)  # A4 portrait
        fig.patch.set_facecolor("#ffffff")
        ax = fig.add_axes([0.07, 0.06, 0.86, 0.88])
        ax.axis("off")

        # Banner
        ax.text(
            0.0, 0.98, __app_name__,
            fontsize=14, fontweight="bold", color="#0f172a", va="top",
        )
        ax.text(
            0.0, 0.945, f"{report_title}   |   Generated: {timestamp}",
            fontsize=9.5, color="#334155", va="top",
        )
        ax.plot([0.0, 1.0], [0.925, 0.925], color="#0284c7", linewidth=1.6, transform=ax.transAxes)

        y_cursor = 0.90
        if summary_rows:
            ax.text(0.0, y_cursor, "Calculation Summary", fontsize=11, fontweight="bold", color="#0284c7", va="top")
            y_cursor -= 0.025
            # Draw clean table rows
            row_h = 0.024
            col_x = [0.0, 0.36, 0.70]
            # Header bar
            ax.add_patch(
                _rect_patch(0.0, y_cursor - row_h, 1.0, row_h, "#e2e8f0")
            )
            for cx, col_lbl in zip(col_x, ("Parameter", "Primary Value", "Secondary / Notes")):
                ax.text(cx + 0.01, y_cursor - row_h * 0.5, col_lbl, fontsize=8.5, fontweight="bold", color="#0f172a", va="center")
            y_cursor -= row_h

            for idx, r in enumerate(summary_rows[:18]):
                bg = "#f8fafc" if idx % 2 == 0 else "#ffffff"
                ax.add_patch(_rect_patch(0.0, y_cursor - row_h, 1.0, row_h, bg))
                vals = list(r) + [""] * max(0, 3 - len(r))
                for cx, txt in zip(col_x, vals[:3]):
                    ax.text(cx + 0.01, y_cursor - row_h * 0.5, str(txt)[:48], fontsize=8, color="#1e293b", va="center", family="DejaVu Sans")
                y_cursor -= row_h
            y_cursor -= 0.025

        # Paginate step-by-step derivation lines
        lines = steps_text.splitlines() if steps_text else []
        line_h = 0.0165
        ax.text(0.0, y_cursor, "Step-by-Step Solution & Formulas", fontsize=11, fontweight="bold", color="#0284c7", va="top")
        y_cursor -= 0.024

        idx = 0
        while idx < len(lines) and y_cursor > 0.03:
            ax.text(0.0, y_cursor, lines[idx][:105], fontsize=7.5, color="#0f172a", va="top", family="DejaVu Sans Mono")
            y_cursor -= line_h
            idx += 1

        pdf.savefig(fig, dpi=150)

        # Overflow text pages if needed
        while idx < len(lines):
            fig_cont = Figure(figsize=(8.27, 11.69), dpi=150)
            fig_cont.patch.set_facecolor("#ffffff")
            ax_c = fig_cont.add_axes([0.07, 0.06, 0.86, 0.88])
            ax_c.axis("off")
            ax_c.text(0.0, 0.98, f"{report_title} (continued)", fontsize=11, fontweight="bold", color="#0284c7", va="top")
            yc = 0.94
            while idx < len(lines) and yc > 0.03:
                ax_c.text(0.0, yc, lines[idx][:105], fontsize=7.5, color="#0f172a", va="top", family="DejaVu Sans Mono")
                yc -= line_h
                idx += 1
            pdf.savefig(fig_cont, dpi=150)

        # Append any Matplotlib plot figures
        if figures:
            for plot_fig in figures:
                if plot_fig is not None:
                    pdf.savefig(plot_fig, dpi=150)


def _rect_patch(x: float, y: float, w: float, h: float, facecolor: str):
    from matplotlib.patches import Rectangle
    return Rectangle((x, y), w, h, facecolor=facecolor, edgecolor="#cbd5e1", linewidth=0.4)
