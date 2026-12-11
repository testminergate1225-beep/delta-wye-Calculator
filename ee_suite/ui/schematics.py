"""Interactive vector schematic canvases rendered natively on Tkinter Canvas."""

from __future__ import annotations

import math
import tkinter as tk
from typing import Dict, Optional

from ..core.complex_math import format_polar, format_rect
from ..utils.theme import ThemePalette


class DeltaWyeSchematicCanvas(tk.Canvas):
    """Dynamic side-by-side Delta (Δ) <-> Wye (Y) electrical schematic diagram.

    Automatically rescales when resized, updates impedance labels in real time,
    highlights the active conversion direction with an arrow, and respects Dark/Light themes.
    """

    def __init__(self, parent, palette: ThemePalette, **kwargs):
        kwargs.setdefault("height", 290)
        kwargs.setdefault("highlightthickness", 1)
        super().__init__(parent, **kwargs)
        self._palette = palette
        self._direction = "delta_to_wye"
        self._unit = "Ω"
        self._resistive = False
        self._delta_vals: Dict[str, Optional[complex]] = {"Zab": None, "Zbc": None, "Zca": None}
        self._wye_vals: Dict[str, Optional[complex]] = {"Za": None, "Zb": None, "Zc": None}
        self._status_badge = "Enter impedances to compute"

        self.bind("<Configure>", lambda _e: self.redraw())
        self.apply_theme(palette)

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.configure(
            bg=palette.result_bg,
            highlightbackground=palette.border,
            highlightcolor=palette.accent,
        )
        self.redraw()

    def update_values(
        self,
        direction: str,
        delta_vals: Dict[str, complex],
        wye_vals: Dict[str, complex],
        unit: str = "Ω",
        resistive: bool = False,
        badge: str = "",
    ) -> None:
        self._direction = direction
        self._delta_vals = dict(delta_vals)
        self._wye_vals = dict(wye_vals)
        self._unit = unit
        self._resistive = resistive
        self._status_badge = badge
        self.redraw()

    def _fmt_branch(self, name: str, val: Optional[complex]) -> str:
        if val is None:
            return f"{name}"
        r = format_rect(val, 2, pure_real_omit_j=self._resistive)
        if self._resistive:
            return f"{name} = {r} {self._unit}"
        p = format_polar(val, 2)
        return f"{name} = {r} {self._unit}\n({p})"

    def _draw_impedance_box(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: str,
        box_len: float = 34,
        box_w: float = 12,
    ) -> None:
        """Draw a wire from (x1,y1) to (x2,y2) with an IEC-style impedance rectangle centered on it."""
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            return
        ux, uy = dx / dist, dy / dist
        px, py = -uy, ux  # perpendicular unit vector

        mx, my = (x1 + x2) * 0.5, (y1 + y2) * 0.5
        half_l = min(box_len * 0.5, dist * 0.30)
        half_w = box_w * 0.5

        # Leads
        lx1, ly1 = mx - ux * half_l, my - uy * half_l
        lx2, ly2 = mx + ux * half_l, my + uy * half_l
        self.create_line(x1, y1, lx1, ly1, fill=color, width=2.4)
        self.create_line(lx2, ly2, x2, y2, fill=color, width=2.4)

        # Box polygon
        pts = [
            lx1 + px * half_w, ly1 + py * half_w,
            lx2 + px * half_w, ly2 + py * half_w,
            lx2 - px * half_w, ly2 - py * half_w,
            lx1 - px * half_w, ly1 - py * half_w,
        ]
        self.create_polygon(
            pts,
            fill=self._palette.panel,
            outline=color,
            width=2.2,
        )

    def _draw_terminal(self, x: float, y: float, label: str, dx: float, dy: float, color: str) -> None:
        r = 5.5
        self.create_oval(
            x - r, y - r, x + r, y + r,
            fill=color,
            outline=self._palette.fg,
            width=1.4,
        )
        self.create_text(
            x + dx,
            y + dy,
            text=label,
            fill=self._palette.fg,
            font=("Segoe UI", 10, "bold"),
        )

    def redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), 520)
        h = max(self.winfo_height(), 270)
        pal = self._palette

        # Subtle top header banner
        self.create_text(
            14, 14,
            text="LIVE EQUIVALENT NETWORK SCHEMATIC",
            anchor="w",
            fill=pal.fg_dim,
            font=("Segoe UI", 8, "bold"),
        )
        if self._status_badge:
            self.create_text(
                w - 14, 14,
                text=self._status_badge,
                anchor="e",
                fill=pal.ok,
                font=("Segoe UI", 8, "bold"),
            )

        # Geometry layout: left half = Delta, right half = Wye
        cx_d = w * 0.25
        cx_y = w * 0.75
        cy = h * 0.56
        radius = min(w * 0.16, h * 0.34, 108)

        # Section headers
        self.create_text(
            cx_d, 36,
            text="DELTA (Δ) CONFIGURATION",
            fill=pal.delta,
            font=("Segoe UI", 10, "bold"),
        )
        self.create_text(
            cx_y, 36,
            text="WYE (Y / STAR) CONFIGURATION",
            fill=pal.wye,
            font=("Segoe UI", 10, "bold"),
        )

        # Center directional conversion arrow
        ax_mid = w * 0.50
        ay_mid = cy
        arrow_span = min(46, w * 0.06)
        if self._direction == "delta_to_wye":
            self.create_line(
                ax_mid - arrow_span, ay_mid,
                ax_mid + arrow_span, ay_mid,
                arrow=tk.LAST,
                arrowshape=(11, 14, 5),
                fill=pal.delta,
                width=3.2,
            )
            self.create_text(
                ax_mid, ay_mid - 20,
                text="Δ → Y",
                fill=pal.delta,
                font=("Segoe UI", 11, "bold"),
            )
            self.create_text(
                ax_mid, ay_mid + 20,
                text="Za = Zab·Zca / ZΣ",
                fill=pal.fg_dim,
                font=("Consolas", 8),
            )
        else:
            self.create_line(
                ax_mid + arrow_span, ay_mid,
                ax_mid - arrow_span, ay_mid,
                arrow=tk.LAST,
                arrowshape=(11, 14, 5),
                fill=pal.wye,
                width=3.2,
            )
            self.create_text(
                ax_mid, ay_mid - 20,
                text="Y → Δ",
                fill=pal.wye,
                font=("Segoe UI", 11, "bold"),
            )
            self.create_text(
                ax_mid, ay_mid + 20,
                text="Zab = Zp / Zc",
                fill=pal.fg_dim,
                font=("Consolas", 8),
            )

        # ── DELTA TRIANGLE (A = Top, B = Bottom-Left, C = Bottom-Right) ──
        da = (cx_d, cy - radius * 0.88)
        db = (cx_d - radius * 0.92, cy + radius * 0.72)
        dc = (cx_d + radius * 0.92, cy + radius * 0.72)

        self._draw_impedance_box(*da, *db, pal.delta)
        self._draw_impedance_box(*db, *dc, pal.delta)
        self._draw_impedance_box(*dc, *da, pal.delta)

        self._draw_terminal(*da, "A", 0, -16, pal.delta)
        self._draw_terminal(*db, "B", -16, 12, pal.delta)
        self._draw_terminal(*dc, "C", 16, 12, pal.delta)

        # Branch value annotations for Delta
        self.create_text(
            (da[0] + db[0]) * 0.5 - 56,
            (da[1] + db[1]) * 0.5 - 6,
            text=self._fmt_branch("Zab", self._delta_vals.get("Zab")),
            fill=pal.fg,
            font=("Consolas", 8),
            justify="right",
        )
        self.create_text(
            (da[0] + dc[0]) * 0.5 + 56,
            (da[1] + dc[1]) * 0.5 - 6,
            text=self._fmt_branch("Zca", self._delta_vals.get("Zca")),
            fill=pal.fg,
            font=("Consolas", 8),
            justify="left",
        )
        self.create_text(
            (db[0] + dc[0]) * 0.5,
            db[1] + 24,
            text=self._fmt_branch("Zbc", self._delta_vals.get("Zbc")),
            fill=pal.fg,
            font=("Consolas", 8),
            justify="center",
        )

        # ── WYE STAR (A = Top, B = Bottom-Left, C = Bottom-Right, N = Center) ──
        yn = (cx_y, cy + radius * 0.08)
        ya = (cx_y, cy - radius * 0.88)
        yb = (cx_y - radius * 0.92, cy + radius * 0.72)
        yc = (cx_y + radius * 0.92, cy + radius * 0.72)

        self._draw_impedance_box(*yn, *ya, pal.wye, box_len=28, box_w=11)
        self._draw_impedance_box(*yn, *yb, pal.wye, box_len=28, box_w=11)
        self._draw_impedance_box(*yn, *yc, pal.wye, box_len=28, box_w=11)

        self._draw_terminal(*ya, "A", 0, -16, pal.wye)
        self._draw_terminal(*yb, "B", -16, 12, pal.wye)
        self._draw_terminal(*yc, "C", 16, 12, pal.wye)
        self._draw_terminal(*yn, "N", 0, 18, pal.accent)

        # Branch value annotations for Wye
        self.create_text(
            ya[0] + 64,
            (ya[1] + yn[1]) * 0.5,
            text=self._fmt_branch("Za", self._wye_vals.get("Za")),
            fill=pal.fg,
            font=("Consolas", 8),
            justify="left",
        )
        self.create_text(
            (yb[0] + yn[0]) * 0.5 - 52,
            (yb[1] + yn[1]) * 0.5 - 16,
            text=self._fmt_branch("Zb", self._wye_vals.get("Zb")),
            fill=pal.fg,
            font=("Consolas", 8),
            justify="right",
        )
        self.create_text(
            (yc[0] + yn[0]) * 0.5 + 52,
            (yc[1] + yn[1]) * 0.5 - 16,
            text=self._fmt_branch("Zc", self._wye_vals.get("Zc")),
            fill=pal.fg,
            font=("Consolas", 8),
            justify="left",
        )
