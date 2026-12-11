"""Tab 1: Enhanced DELTA <-> WYE (Star-Delta) Converter GUI."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, Dict, Optional

from ..core.complex_math import format_polar, format_rect, parse_complex
from ..core.delta_wye import DeltaWyeResult, delta_to_wye, wye_to_delta
from ..core.units import get_units
from ..utils.theme import FONT_BODY, FONT_HEAD, FONT_MONO, FONT_SMALL, ThemePalette
from .schematics import DeltaWyeSchematicCanvas
from .widgets import KPICard, ScrollableFrame, SolutionViewer, set_entry_readonly


class DeltaWyeTab(ttk.Frame):
    """Bidirectional Delta <-> Wye Converter with real-time calculation & live schematic."""

    def __init__(
        self,
        parent,
        palette: ThemePalette,
        on_result_updated: Optional[Callable[[DeltaWyeResult], None]] = None,
        on_send_to_circuit: Optional[Callable[[DeltaWyeResult], None]] = None,
        on_send_to_transient: Optional[Callable[[DeltaWyeResult], None]] = None,
        on_send_to_txline: Optional[Callable[[DeltaWyeResult], None]] = None,
    ):
        super().__init__(parent, style="TFrame")
        self._palette = palette
        self._on_result_updated = on_result_updated
        self._on_send_to_circuit = on_send_to_circuit
        self._on_send_to_transient = on_send_to_transient
        self._on_send_to_txline = on_send_to_txline

        self.latest_result: Optional[DeltaWyeResult] = None
        self._debounce_id: Optional[str] = None
        self._syncing = False

        # Control variables
        self.direction_var = tk.StringVar(value="delta_to_wye")
        self.balanced_var = tk.BooleanVar(value=False)
        self.realtime_var = tk.BooleanVar(value=True)
        self.unit_var = tk.StringVar(value="Ω")
        self.precision_var = tk.IntVar(value=4)

        # Input variables (Delta)
        self.zab_var = tk.StringVar(value="12 + j9")
        self.zbc_var = tk.StringVar(value="15 + j12")
        self.zca_var = tk.StringVar(value="18 - j6")

        # Input variables (Wye)
        self.za_var = tk.StringVar(value="4 + j3")
        self.zb_var = tk.StringVar(value="5 + j4")
        self.zc_var = tk.StringVar(value="6 - j2")

        self.status_var = tk.StringVar(value="Ready — supports R, R±jX, or r∠θ°")

        self._build_ui()
        self._bind_traces()
        self.apply_theme(palette)
        self.compute(silent=True)

    def _build_ui(self) -> None:
        paned = ttk.PanedWindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=6, pady=6)

        # ── LEFT PANE: Scrollable Controls & Results ─────────────────────────
        left_scroll = ScrollableFrame(paned, self._palette)
        self._left_scroll = left_scroll
        paned.add(left_scroll, weight=2)
        left = left_scroll.inner

        # 1. Options Card
        opt_card = ttk.LabelFrame(left, text=" Conversion Settings ", style="Card.TLabelframe", padding=8)
        opt_card.pack(fill="x", padx=4, pady=(2, 6))

        dir_row = ttk.Frame(opt_card, style="Panel.TFrame")
        dir_row.pack(fill="x", pady=(0, 6))
        ttk.Label(dir_row, text="Direction:", style="Panel.TLabel").pack(side="left", padx=(0, 8))
        ttk.Radiobutton(
            dir_row,
            text="Delta (Δ) → Wye (Y)",
            variable=self.direction_var,
            value="delta_to_wye",
            command=self._on_direction_changed,
        ).pack(side="left", padx=(0, 10))
        ttk.Radiobutton(
            dir_row,
            text="Wye (Y) → Delta (Δ)",
            variable=self.direction_var,
            value="wye_to_delta",
            command=self._on_direction_changed,
        ).pack(side="left")

        cfg_row = ttk.Frame(opt_card, style="Panel.TFrame")
        cfg_row.pack(fill="x", pady=(0, 6))
        ttk.Checkbutton(
            cfg_row,
            text="Balanced Network (Z₁=Z₂=Z₃)",
            variable=self.balanced_var,
            command=self._on_balanced_toggled,
        ).pack(side="left", padx=(0, 10))
        ttk.Checkbutton(
            cfg_row,
            text="Real-Time Auto-Calc",
            variable=self.realtime_var,
        ).pack(side="left")

        unit_row = ttk.Frame(opt_card, style="Panel.TFrame")
        unit_row.pack(fill="x")
        ttk.Label(unit_row, text="Unit:", style="Panel.TLabel").pack(side="left", padx=(0, 4))
        unit_cb = ttk.Combobox(
            unit_row,
            textvariable=self.unit_var,
            values=get_units("impedance"),
            state="readonly",
            width=6,
        )
        unit_cb.pack(side="left", padx=(0, 12))
        unit_cb.bind("<<ComboboxSelected>>", lambda _e: self.compute(silent=True))

        ttk.Label(unit_row, text="Decimals:", style="Panel.TLabel").pack(side="left", padx=(0, 4))
        prec_cb = ttk.Combobox(
            unit_row,
            textvariable=self.precision_var,
            values=[2, 3, 4, 6],
            state="readonly",
            width=4,
        )
        prec_cb.pack(side="left", padx=(0, 12))
        prec_cb.bind("<<ComboboxSelected>>", lambda _e: self.compute(silent=True))

        # Presets dropdown
        ttk.Label(unit_row, text="Preset:", style="Panel.TLabel").pack(side="left", padx=(0, 4))
        self.preset_var = tk.StringVar(value="Unbalanced AC")
        preset_cb = ttk.Combobox(
            unit_row,
            textvariable=self.preset_var,
            values=[
                "Unbalanced AC",
                "Balanced 3Φ Inductive",
                "Balanced Pure Resistive",
                "Unbalanced Resistive",
                "Capacitive Polar Input",
            ],
            state="readonly",
            width=19,
        )
        preset_cb.pack(side="left", fill="x", expand=True)
        preset_cb.bind("<<ComboboxSelected>>", self._apply_preset)

        # 2. Input Card (Switches cleanly between Delta & Wye inputs)
        self.input_card = ttk.LabelFrame(
            left, text=" Delta (Δ) Input Impedances ", style="Delta.TLabelframe", padding=8
        )
        self.input_card.pack(fill="x", padx=4, pady=(0, 6))

        ttk.Label(
            self.input_card,
            text="Accepts pure R (e.g. 30), rectangular (12+j9, 18-j6), or polar (15∠36.87).",
            style="Dim.TLabel",
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))

        self._in_labels: list[ttk.Label] = []
        self._in_entries: list[ttk.Entry] = []
        self._in_polar_labels: list[ttk.Label] = []

        for idx, (lbl_txt, var) in enumerate(
            [("Zab :", self.zab_var), ("Zbc :", self.zbc_var), ("Zca :", self.zca_var)],
            start=1,
        ):
            lbl = ttk.Label(self.input_card, text=lbl_txt, style="Delta.TLabel", width=7)
            lbl.grid(row=idx, column=0, sticky="w", pady=3)
            ent = ttk.Entry(self.input_card, textvariable=var, width=22, font=FONT_MONO)
            ent.grid(row=idx, column=1, sticky="ew", padx=6, pady=3)
            ent.bind("<Return>", lambda _e: self.compute(silent=False))
            plbl = ttk.Label(self.input_card, text="", style="Dim.TLabel", width=18)
            plbl.grid(row=idx, column=2, sticky="w", pady=3)
            self._in_labels.append(lbl)
            self._in_entries.append(ent)
            self._in_polar_labels.append(plbl)

        self.input_card.columnconfigure(1, weight=1)

        # Action Buttons Row
        act_row = ttk.Frame(self.input_card, style="Panel.TFrame")
        act_row.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(8, 2))
        self.compute_btn = ttk.Button(
            act_row, text="Compute Δ → Y", style="Delta.TButton", command=lambda: self.compute(silent=False)
        )
        self.compute_btn.pack(side="left", padx=(0, 6))
        ttk.Button(act_row, text="Swap Results ↔ Input", command=self._swap_direction_with_results).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(act_row, text="Clear", command=self._clear_inputs, width=7).pack(side="right")

        # Inline status label
        self.status_lbl = tk.Label(
            self.input_card,
            textvariable=self.status_var,
            font=FONT_SMALL,
            anchor="w",
        )
        self.status_lbl.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(4, 0))

        # 3. Output Results Card
        self.output_card = ttk.LabelFrame(
            left, text=" Equivalent Wye (Y) Results ", style="Wye.TLabelframe", padding=8
        )
        self.output_card.pack(fill="x", padx=4, pady=(0, 6))

        ttk.Label(self.output_card, text="Branch", style="Dim.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(self.output_card, text="Rectangular (R ± jX)", style="Dim.TLabel").grid(row=0, column=1, sticky="w", padx=4)
        ttk.Label(self.output_card, text="Polar (r ∠ θ°)", style="Dim.TLabel").grid(row=0, column=2, sticky="w", padx=4)

        self._out_labels: list[ttk.Label] = []
        self._out_rect_entries: list[ttk.Entry] = []
        self._out_polar_entries: list[ttk.Entry] = []

        for idx, name in enumerate(["Za :", "Zb :", "Zc :"], start=1):
            lbl = ttk.Label(self.output_card, text=name, style="Wye.TLabel", width=6)
            lbl.grid(row=idx, column=0, sticky="w", pady=3)
            e_rect = ttk.Entry(self.output_card, state="readonly", width=21, font=FONT_MONO)
            e_rect.grid(row=idx, column=1, sticky="ew", padx=4, pady=3)
            e_pol = ttk.Entry(self.output_card, state="readonly", width=19, font=FONT_MONO)
            e_pol.grid(row=idx, column=2, sticky="ew", padx=4, pady=3)
            self._out_labels.append(lbl)
            self._out_rect_entries.append(e_rect)
            self._out_polar_entries.append(e_pol)

        self.output_card.columnconfigure(1, weight=1)
        self.output_card.columnconfigure(2, weight=1)

        # Intermediate & Formula Reference Box
        self.formula_lbl = tk.Label(
            self.output_card,
            text="",
            font=FONT_MONO,
            justify="left",
            anchor="w",
            padx=8,
            pady=6,
            bd=1,
            relief="solid",
        )
        self.formula_lbl.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(8, 4))

        # 4. Integration Bridge Card (Send to other engineering modules)
        bridge_card = ttk.LabelFrame(
            left, text=" Send Converted Network To Other Modules ", style="Card.TLabelframe", padding=8
        )
        bridge_card.pack(fill="x", padx=4, pady=(0, 6))

        ttk.Button(
            bridge_card,
            text="Circuit Analysis →",
            command=self._handle_send_circuit,
        ).pack(side="left", expand=True, fill="x", padx=(0, 4))
        ttk.Button(
            bridge_card,
            text="Transient Calc →",
            command=self._handle_send_transient,
        ).pack(side="left", expand=True, fill="x", padx=2)
        ttk.Button(
            bridge_card,
            text="Transmission Line →",
            command=self._handle_send_txline,
        ).pack(side="left", expand=True, fill="x", padx=(4, 0))

        # ── RIGHT PANE: KPI Strip + Live Schematic + Step-by-Step Solution ───
        right = ttk.Frame(paned, style="TFrame")
        paned.add(right, weight=3)

        # KPI Row
        kpi_row = ttk.Frame(right, style="TFrame")
        kpi_row.pack(fill="x", padx=4, pady=(2, 6))
        self.kpi_type = KPICard(kpi_row, "NETWORK TYPE", "—", "", "accent", self._palette)
        self.kpi_inter = KPICard(kpi_row, "INTERMEDIATE (ZΣ / ZP)", "—", "", "delta", self._palette)
        self.kpi_err = KPICard(kpi_row, "ROUND-TRIP ACCURACY", "—", "Numerical stability", "ok", self._palette)
        for card in (self.kpi_type, self.kpi_inter, self.kpi_err):
            card.pack(side="left", fill="x", expand=True, padx=3)

        # Vertical split: Schematic (top) + Step-by-Step Solution (bottom)
        vpaned = ttk.PanedWindow(right, orient="vertical")
        vpaned.pack(fill="both", expand=True, padx=4, pady=(0, 2))

        schem_frame = ttk.Frame(vpaned, style="Panel.TFrame")
        self.schematic = DeltaWyeSchematicCanvas(schem_frame, self._palette)
        self.schematic.pack(fill="both", expand=True, padx=2, pady=2)
        vpaned.add(schem_frame, weight=3)

        self.solution = SolutionViewer(
            vpaned, self._palette, title="Delta ↔ Wye Step-by-Step Derivation"
        )
        vpaned.add(self.solution, weight=2)

    def _bind_traces(self) -> None:
        for var in (self.zab_var, self.zbc_var, self.zca_var, self.za_var, self.zb_var, self.zc_var):
            var.trace_add("write", self._on_input_changed)

    def _active_input_vars(self):
        if self.direction_var.get() == "delta_to_wye":
            return [self.zab_var, self.zbc_var, self.zca_var]
        return [self.za_var, self.zb_var, self.zc_var]

    def _on_balanced_toggled(self) -> None:
        is_bal = self.balanced_var.get()
        vars_ = self._active_input_vars()
        if is_bal:
            self._syncing = True
            v0 = vars_[0].get()
            vars_[1].set(v0)
            vars_[2].set(v0)
            self._syncing = False
            self._in_entries[1].configure(state="disabled")
            self._in_entries[2].configure(state="disabled")
        else:
            self._in_entries[1].configure(state="normal")
            self._in_entries[2].configure(state="normal")
        self.compute(silent=True)

    def _on_direction_changed(self) -> None:
        is_d2w = self.direction_var.get() == "delta_to_wye"
        if is_d2w:
            self.input_card.configure(text=" Delta (Δ) Input Impedances ", style="Delta.TLabelframe")
            self.output_card.configure(text=" Equivalent Wye (Y) Results ", style="Wye.TLabelframe")
            self.compute_btn.configure(text="Compute Δ → Y", style="Delta.TButton")
            in_names = ("Zab :", "Zbc :", "Zca :")
            out_names = ("Za :", "Zb :", "Zc :")
            in_vars = (self.zab_var, self.zbc_var, self.zca_var)
            in_style, out_style = "Delta.TLabel", "Wye.TLabel"
        else:
            self.input_card.configure(text=" Wye (Y) Input Impedances ", style="Wye.TLabelframe")
            self.output_card.configure(text=" Equivalent Delta (Δ) Results ", style="Delta.TLabelframe")
            self.compute_btn.configure(text="Compute Y → Δ", style="Wye.TButton")
            in_names = ("Za :", "Zb :", "Zc :")
            out_names = ("Zab :", "Zbc :", "Zca :")
            in_vars = (self.za_var, self.zb_var, self.zc_var)
            in_style, out_style = "Wye.TLabel", "Delta.TLabel"

        for lbl, ent, var, txt in zip(self._in_labels, self._in_entries, in_vars, in_names):
            lbl.configure(text=txt, style=in_style)
            ent.configure(textvariable=var)
        for lbl, txt in zip(self._out_labels, out_names):
            lbl.configure(text=txt, style=out_style)

        self._on_balanced_toggled()
        self.compute(silent=True)

    def _on_input_changed(self, *_args) -> None:
        if self._syncing:
            return
        if self.balanced_var.get():
            vars_ = self._active_input_vars()
            self._syncing = True
            v0 = vars_[0].get()
            vars_[1].set(v0)
            vars_[2].set(v0)
            self._syncing = False

        if not self.realtime_var.get():
            return
        if self._debounce_id is not None:
            self.after_cancel(self._debounce_id)
        self._debounce_id = self.after(180, lambda: self.compute(silent=True))

    def _apply_preset(self, _event=None) -> None:
        choice = self.preset_var.get()
        self._syncing = True
        if choice == "Unbalanced AC":
            self.direction_var.set("delta_to_wye")
            self.balanced_var.set(False)
            self.unit_var.set("Ω")
            self.zab_var.set("12 + j9")
            self.zbc_var.set("15 + j12")
            self.zca_var.set("18 - j6")
        elif choice == "Balanced 3Φ Inductive":
            self.direction_var.set("delta_to_wye")
            self.balanced_var.set(True)
            self.unit_var.set("Ω")
            self.zab_var.set("24 + j18")
            self.zbc_var.set("24 + j18")
            self.zca_var.set("24 + j18")
        elif choice == "Balanced Pure Resistive":
            self.direction_var.set("delta_to_wye")
            self.balanced_var.set(True)
            self.unit_var.set("Ω")
            self.zab_var.set("30")
            self.zbc_var.set("30")
            self.zca_var.set("30")
        elif choice == "Unbalanced Resistive":
            self.direction_var.set("wye_to_delta")
            self.balanced_var.set(False)
            self.unit_var.set("kΩ")
            self.za_var.set("10")
            self.zb_var.set("20")
            self.zc_var.set("30")
        elif choice == "Capacitive Polar Input":
            self.direction_var.set("delta_to_wye")
            self.balanced_var.set(False)
            self.unit_var.set("Ω")
            self.zab_var.set("25∠-30")
            self.zbc_var.set("30∠45")
            self.zca_var.set("20∠-60")
        self._syncing = False
        self._on_direction_changed()

    def _swap_direction_with_results(self) -> None:
        """Load the current calculated outputs as inputs for the reverse conversion."""
        if self.latest_result is None:
            return
        res = self.latest_result
        prec = int(self.precision_var.get())
        self._syncing = True
        self.balanced_var.set(False)
        if res.direction == "delta_to_wye":
            w = res.wye_display
            self.za_var.set(format_rect(w["Za"], prec, pure_real_omit_j=res.is_resistive))
            self.zb_var.set(format_rect(w["Zb"], prec, pure_real_omit_j=res.is_resistive))
            self.zc_var.set(format_rect(w["Zc"], prec, pure_real_omit_j=res.is_resistive))
            self.direction_var.set("wye_to_delta")
        else:
            d = res.delta_display
            self.zab_var.set(format_rect(d["Zab"], prec, pure_real_omit_j=res.is_resistive))
            self.zbc_var.set(format_rect(d["Zbc"], prec, pure_real_omit_j=res.is_resistive))
            self.zca_var.set(format_rect(d["Zca"], prec, pure_real_omit_j=res.is_resistive))
            self.direction_var.set("delta_to_wye")
        self._syncing = False
        self._on_direction_changed()

    def _clear_inputs(self) -> None:
        self._syncing = True
        for var in self._active_input_vars():
            var.set("")
        self._syncing = False
        for e in self._out_rect_entries + self._out_polar_entries:
            set_entry_readonly(e, "")
        for lbl in self._in_polar_labels:
            lbl.configure(text="")
        self.status_var.set("Inputs cleared.")

    def compute(self, silent: bool = False) -> None:
        self._debounce_id = None
        direction = self.direction_var.get()
        unit = self.unit_var.get()
        prec = int(self.precision_var.get())

        names = ("Zab", "Zbc", "Zca") if direction == "delta_to_wye" else ("Za", "Zb", "Zc")
        vars_ = self._active_input_vars()

        try:
            vals = [parse_complex(v.get(), field_name=n) for v, n in zip(vars_, names)]
            for lbl, val in zip(self._in_polar_labels, vals):
                lbl.configure(text=format_polar(val, 2, unit))

            if direction == "delta_to_wye":
                res = delta_to_wye(vals[0], vals[1], vals[2], unit=unit, precision=prec)
                out_vals = [res.wye_display["Za"], res.wye_display["Zb"], res.wye_display["Zc"]]
                formula_txt = (
                    "Formulas (Δ → Y):\n"
                    "  ZΣ = Zab + Zbc + Zca\n"
                    "  Za = (Zab·Zca)/ZΣ   |   Zb = (Zab·Zbc)/ZΣ   |   Zc = (Zbc·Zca)/ZΣ"
                )
            else:
                res = wye_to_delta(vals[0], vals[1], vals[2], unit=unit, precision=prec)
                out_vals = [res.delta_display["Zab"], res.delta_display["Zbc"], res.delta_display["Zca"]]
                formula_txt = (
                    "Formulas (Y → Δ):\n"
                    "  ZP = Za·Zb + Zb·Zc + Zc·Za\n"
                    "  Zab = ZP / Zc   |   Zbc = ZP / Za   |   Zca = ZP / Zb"
                )

            self.latest_result = res

            for e_r, e_p, val in zip(self._out_rect_entries, self._out_polar_entries, out_vals):
                set_entry_readonly(e_r, format_rect(val, prec, unit, pure_real_omit_j=res.is_resistive))
                set_entry_readonly(e_p, format_polar(val, prec, unit))

            self.formula_lbl.configure(text=formula_txt)

            # Update KPI cards
            bal_txt = "Balanced" if res.is_balanced else "Unbalanced"
            mode_txt = "Pure Resistive" if res.is_resistive else "Complex AC"
            self.kpi_type.set_value(bal_txt, mode_txt)

            inter_val = res.in_unit(res.intermediate_si) if direction == "delta_to_wye" else (
                vals[0] * vals[1] + vals[1] * vals[2] + vals[2] * vals[0]
            )
            inter_unit = unit if direction == "delta_to_wye" else f"{unit}²"
            self.kpi_inter.set_value(format_polar(inter_val, 2, inter_unit), res.intermediate_label)
            self.kpi_err.set_value(f"{res.round_trip_error:.2e} Ω", "Exact inverse check")

            # Update schematic & solution
            badge = f"{bal_txt}  •  {mode_txt}"
            self.schematic.update_values(
                direction=direction,
                delta_vals=res.delta_display,
                wye_vals=res.wye_display,
                unit=unit,
                resistive=res.is_resistive,
                badge=badge,
            )
            self.solution.set_text(res.steps_text)
            self.status_var.set("✓ Calculation up to date.")
            self.status_lbl.configure(fg=self._palette.ok)

            if self._on_result_updated:
                self._on_result_updated(res)

        except Exception as exc:
            self.status_var.set(f"⚠ {str(exc).splitlines()[0]}")
            self.status_lbl.configure(fg=self._palette.err)
            if not silent:
                messagebox.showerror("Delta ↔ Wye Input / Calculation Error", str(exc))

    def _handle_send_circuit(self) -> None:
        if self.latest_result is None:
            self.compute(silent=False)
        if self.latest_result and self._on_send_to_circuit:
            self._on_send_to_circuit(self.latest_result)

    def _handle_send_transient(self) -> None:
        if self.latest_result is None:
            self.compute(silent=False)
        if self.latest_result and self._on_send_to_transient:
            self._on_send_to_transient(self.latest_result)

    def _handle_send_txline(self) -> None:
        if self.latest_result is None:
            self.compute(silent=False)
        if self.latest_result and self._on_send_to_txline:
            self._on_send_to_txline(self.latest_result)

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._left_scroll.apply_theme(palette)
        self.schematic.apply_theme(palette)
        self.solution.apply_theme(palette)
        for card in (self.kpi_type, self.kpi_inter, self.kpi_err):
            card.apply_theme(palette)
        self.status_lbl.configure(bg=palette.panel, fg=palette.ok)
        self.formula_lbl.configure(
            bg=palette.result_bg,
            fg=palette.fg_dim,
            highlightbackground=palette.border,
        )

    def get_state(self) -> Dict[str, Any]:
        return {
            "direction": self.direction_var.get(),
            "balanced": self.balanced_var.get(),
            "realtime": self.realtime_var.get(),
            "unit": self.unit_var.get(),
            "precision": int(self.precision_var.get()),
            "zab": self.zab_var.get(),
            "zbc": self.zbc_var.get(),
            "zca": self.zca_var.get(),
            "za": self.za_var.get(),
            "zb": self.zb_var.get(),
            "zc": self.zc_var.get(),
        }

    def set_state(self, state: Dict[str, Any]) -> None:
        self._syncing = True
        self.direction_var.set(state.get("direction", "delta_to_wye"))
        self.balanced_var.set(bool(state.get("balanced", False)))
        self.realtime_var.set(bool(state.get("realtime", True)))
        self.unit_var.set(state.get("unit", "Ω"))
        self.precision_var.set(int(state.get("precision", 4)))
        self.zab_var.set(state.get("zab", "12 + j9"))
        self.zbc_var.set(state.get("zbc", "15 + j12"))
        self.zca_var.set(state.get("zca", "18 - j6"))
        self.za_var.set(state.get("za", "4 + j3"))
        self.zb_var.set(state.get("zb", "5 + j4"))
        self.zc_var.set(state.get("zc", "6 - j2"))
        self._syncing = False
        self._on_direction_changed()

    def get_export_data(self):
        res = self.latest_result
        if res is None:
            return "Delta ↔ Wye Converter", [], "", []
        return "Delta ↔ Wye Converter", res.summary_rows, res.steps_text, []
