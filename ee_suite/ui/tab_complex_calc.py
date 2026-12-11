"""Tab 5: Polar <-> Rectangular Converter & Complex Number Calculator."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Tuple

from ..core.complex_math import (
    complex_op,
    detect_format,
    format_both,
    format_polar,
    format_rect,
    parse_complex,
)
from ..utils.theme import FONT_MONO, ThemePalette
from .widgets import SolutionViewer, set_entry_readonly


class ComplexCalcTab(ttk.Frame):
    """Polar <-> Rectangular converter and mixed-mode Complex Number Calculator."""

    def __init__(self, parent, palette: ThemePalette):
        super().__init__(parent, style="TFrame")
        self._palette = palette
        self._history: List[str] = []
        self._summary_rows: List[Tuple[str, str, str]] = []

        self.rect_in_var = tk.StringVar(value="3 + j4")
        self.pol_in_var = tk.StringVar(value="10∠30")
        self.op_a_var = tk.StringVar(value="12 + j9")
        self.op_b_var = tk.StringVar(value="5∠-36.87")
        self.op_sel_var = tk.StringVar(value="+")
        self.prec_var = tk.IntVar(value=6)

        self._build_ui()
        self.apply_theme(palette)

    def _build_ui(self) -> None:
        container = ttk.Frame(self, style="TFrame")
        container.pack(fill="both", expand=True, padx=10, pady=8)

        # Top Row: Two side-by-side conversion cards
        top_row = ttk.Frame(container, style="TFrame")
        top_row.pack(fill="x", pady=(0, 8))

        # Left: Rectangular -> Polar
        r2p = ttk.LabelFrame(top_row, text=" Rectangular (a ± jb)  →  Polar (r ∠ θ°) ", style="Delta.TLabelframe", padding=10)
        r2p.pack(side="left", fill="both", expand=True, padx=(0, 5))
        ttk.Label(r2p, text="Rectangular:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=4)
        e_r = ttk.Entry(r2p, textvariable=self.rect_in_var, font=FONT_MONO, width=26)
        e_r.grid(row=0, column=1, sticky="ew", padx=6, pady=4)
        e_r.bind("<Return>", lambda _e: self._convert_r2p())
        ttk.Button(r2p, text="Convert → Polar", style="Delta.TButton", command=self._convert_r2p).grid(row=0, column=2, padx=4)

        ttk.Label(r2p, text="Polar Result:", style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=4)
        self.r2p_out = ttk.Entry(r2p, state="readonly", font=FONT_MONO, width=26)
        self.r2p_out.grid(row=1, column=1, columnspan=2, sticky="ew", padx=6, pady=4)
        r2p.columnconfigure(1, weight=1)

        # Right: Polar -> Rectangular
        p2r = ttk.LabelFrame(top_row, text=" Polar (r ∠ θ°)  →  Rectangular (a ± jb) ", style="Wye.TLabelframe", padding=10)
        p2r.pack(side="left", fill="both", expand=True, padx=(5, 0))
        ttk.Label(p2r, text="Polar (deg):", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=4)
        e_p = ttk.Entry(p2r, textvariable=self.pol_in_var, font=FONT_MONO, width=26)
        e_p.grid(row=0, column=1, sticky="ew", padx=6, pady=4)
        e_p.bind("<Return>", lambda _e: self._convert_p2r())
        ttk.Button(p2r, text="Convert → Rect", style="Wye.TButton", command=self._convert_p2r).grid(row=0, column=2, padx=4)

        ttk.Label(p2r, text="Rect Result:", style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=4)
        self.p2r_out = ttk.Entry(p2r, state="readonly", font=FONT_MONO, width=26)
        self.p2r_out.grid(row=1, column=1, columnspan=2, sticky="ew", padx=6, pady=4)
        p2r.columnconfigure(1, weight=1)

        # Middle Card: Mixed-Mode Complex Arithmetic Calculator
        calc = ttk.LabelFrame(container, text=" Complex Number Calculator (Auto-Detects Rect / Polar / Real) ", style="Card.TLabelframe", padding=10)
        calc.pack(fill="x", pady=(0, 8))

        ttk.Label(calc, text="Operand A:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=4)
        e_a = ttk.Entry(calc, textvariable=self.op_a_var, font=FONT_MONO, width=24)
        e_a.grid(row=0, column=1, sticky="ew", padx=6, pady=4)
        e_a.bind("<Return>", lambda _e: self._compute_op())

        ttk.Label(calc, text="Operation:", style="Panel.TLabel").grid(row=0, column=2, sticky="w", padx=(8, 2))
        op_cb = ttk.Combobox(calc, textvariable=self.op_sel_var, values=["+", "-", "*", "/", "|| (Parallel)"], state="readonly", width=13)
        op_cb.grid(row=0, column=3, padx=4)

        ttk.Label(calc, text="Operand B:", style="Panel.TLabel").grid(row=0, column=4, sticky="w", padx=(8, 2))
        e_b = ttk.Entry(calc, textvariable=self.op_b_var, font=FONT_MONO, width=24)
        e_b.grid(row=0, column=5, sticky="ew", padx=6, pady=4)
        e_b.bind("<Return>", lambda _e: self._compute_op())

        ttk.Label(calc, text="Decimals:", style="Panel.TLabel").grid(row=0, column=6, sticky="w", padx=(8, 2))
        ttk.Combobox(calc, textvariable=self.prec_var, values=[2, 4, 6, 8, 12], state="readonly", width=4).grid(row=0, column=7, padx=4)

        ttk.Button(calc, text="Compute", style="Accent.TButton", command=self._compute_op).grid(row=0, column=8, padx=(8, 0))

        ttk.Label(calc, text="Result (Rect):", style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=6)
        self.calc_rect_out = ttk.Entry(calc, state="readonly", font=FONT_MONO)
        self.calc_rect_out.grid(row=1, column=1, columnspan=3, sticky="ew", padx=6, pady=6)

        ttk.Label(calc, text="Result (Polar):", style="Panel.TLabel").grid(row=1, column=4, sticky="w", padx=(8, 2), pady=6)
        self.calc_pol_out = ttk.Entry(calc, state="readonly", font=FONT_MONO)
        self.calc_pol_out.grid(row=1, column=5, columnspan=4, sticky="ew", padx=6, pady=6)

        calc.columnconfigure(1, weight=1)
        calc.columnconfigure(5, weight=1)

        # Bottom: History & Step-by-Step Tape
        self.solution = SolutionViewer(container, self._palette, title="Complex Calculator History & Derivations")
        self.solution.pack(fill="both", expand=True)

        # Initial run
        self._convert_r2p(silent=True)
        self._convert_p2r(silent=True)
        self._compute_op(silent=True)

    def _append_log(self, entry: str) -> None:
        self._history.append(entry)
        self.solution.set_text("\n\n".join(self._history[-40:]))

    def _convert_r2p(self, silent: bool = False) -> None:
        try:
            prec = int(self.prec_var.get())
            z = parse_complex(self.rect_in_var.get(), "Rectangular Input", allow_polar=True)
            out = format_polar(z, prec)
            set_entry_readonly(self.r2p_out, out)
            self._append_log(f"[Rect → Polar]  {format_rect(z, prec)}  =  {out}")
            self._summary_rows.append(("Rect -> Polar", format_rect(z, prec), out))
        except Exception as exc:
            if not silent:
                messagebox.showerror("Conversion Error", str(exc))

    def _convert_p2r(self, silent: bool = False) -> None:
        try:
            prec = int(self.prec_var.get())
            z = parse_complex(self.pol_in_var.get(), "Polar Input", allow_polar=True)
            out = format_rect(z, prec)
            set_entry_readonly(self.p2r_out, out)
            self._append_log(f"[Polar → Rect]  {format_polar(z, prec)}  =  {out}")
            self._summary_rows.append(("Polar -> Rect", format_polar(z, prec), out))
        except Exception as exc:
            if not silent:
                messagebox.showerror("Conversion Error", str(exc))

    def _compute_op(self, silent: bool = False) -> None:
        try:
            prec = int(self.prec_var.get())
            raw_a = self.op_a_var.get()
            raw_b = self.op_b_var.get()
            fa = detect_format(raw_a)
            fb = detect_format(raw_b)
            a = parse_complex(raw_a, "Operand A")
            b = parse_complex(raw_b, "Operand B")
            op = self.op_sel_var.get()
            if op.startswith("||"):
                from ..core.complex_math import parallel
                res = parallel(a, b)
                op_sym = "||"
            else:
                res = complex_op(a, b, op)
                op_sym = op

            r_str = format_rect(res, prec)
            p_str = format_polar(res, prec)
            set_entry_readonly(self.calc_rect_out, r_str)
            set_entry_readonly(self.calc_pol_out, p_str)

            log = (
                f"[Complex {op_sym}]  ({raw_a.strip()} [{fa}])  {op_sym}  ({raw_b.strip()} [{fb}])\n"
                f"   Rectangular : {r_str}\n"
                f"   Polar       : {p_str}"
            )
            self._append_log(log)
            self._summary_rows.append((f"{raw_a.strip()} {op_sym} {raw_b.strip()}", r_str, p_str))
        except Exception as exc:
            if not silent:
                messagebox.showerror("Complex Arithmetic Error", str(exc))

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.solution.apply_theme(palette)

    def get_state(self) -> Dict[str, Any]:
        return {
            "rect_in": self.rect_in_var.get(),
            "pol_in": self.pol_in_var.get(),
            "op_a": self.op_a_var.get(),
            "op_b": self.op_b_var.get(),
            "op_sel": self.op_sel_var.get(),
            "prec": int(self.prec_var.get()),
        }

    def set_state(self, state: Dict[str, Any]) -> None:
        self.rect_in_var.set(state.get("rect_in", "3 + j4"))
        self.pol_in_var.set(state.get("pol_in", "10∠30"))
        self.op_a_var.set(state.get("op_a", "12 + j9"))
        self.op_b_var.set(state.get("op_b", "5∠-36.87"))
        self.op_sel_var.set(state.get("op_sel", "+"))
        self.prec_var.set(int(state.get("prec", 6)))

    def get_export_data(self):
        return "Complex Number Calculator", self._summary_rows[-20:], self.solution.get_text(), []
