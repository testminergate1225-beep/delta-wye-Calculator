"""Tab 4: Transmission Line Simulator (Key Feature — Receiving End to Sending End)."""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, Dict, Optional

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from matplotlib.patches import Circle, FancyBboxPatch
import numpy as np

from ..core.complex_math import format_polar, format_rect, parse_complex
from ..core.delta_wye import DeltaWyeResult
from ..core.transmission_line import (
    LINE_PRESETS,
    EndNetworkConfig,
    TransmissionLineResult,
    simulate_transmission_line,
)
from ..core.units import format_eng, get_units, to_si
from ..utils.theme import FONT_MONO, ThemePalette, style_matplotlib_figure
from .widgets import KPICard, ScrollableFrame, SolutionViewer, SummaryTable


class TransmissionLineTab(ttk.Frame):
    """Full Receiving-to-Sending Transmission Line Simulator with ABCD cascading & visual profiles."""

    MODEL_CHOICES = [
        ("Short Line (< 80 km)", "short"),
        ("Medium Line — Nominal-π", "medium_pi"),
        ("Medium Line — Nominal-T", "medium_t"),
        ("Long Line — Exact Distributed (Hyperbolic)", "long_exact"),
        ("Long Line — Approx Distributed (Series)", "long_approx"),
    ]

    END_NET_CHOICES = [
        ("None (Direct Connection)", "none"),
        ("Transformer (Ratio + Vector Group + Ztx)", "transformer"),
        ("Delta / Wye Series Impedance", "dw_series"),
        ("Delta / Wye Shunt Compensation", "dw_shunt"),
    ]

    def __init__(
        self,
        parent,
        palette: ThemePalette,
        get_latest_dw: Optional[Callable[[], Optional[DeltaWyeResult]]] = None,
    ):
        super().__init__(parent, style="TFrame")
        self._palette = palette
        self._get_latest_dw = get_latest_dw
        self.latest_result: Optional[TransmissionLineResult] = None

        # Line model & electrical constants
        self.preset_var = tk.StringVar(value="230 kV Long Line - Exact Distributed (320 km)")
        self.model_var = tk.StringVar(value="long_exact")
        self.length_var = tk.StringVar(value="320")
        self.length_unit_var = tk.StringVar(value="km")
        self.freq_var = tk.StringVar(value="60")
        self.r_km_var = tk.StringVar(value="0.055")
        self.l_km_var = tk.StringVar(value="1.05")
        self.c_km_var = tk.StringVar(value="0.0112")
        self.g_km_var = tk.StringVar(value="0.0")

        # Receiving-end load conditions
        self.load_mode_var = tk.StringVar(value="power_pf")
        self.vr_var = tk.StringVar(value="230")
        self.vr_unit_var = tk.StringVar(value="kV")
        self.pr_var = tk.StringVar(value="180")
        self.pr_unit_var = tk.StringVar(value="MW")
        self.sr_var = tk.StringVar(value="195.65")
        self.sr_unit_var = tk.StringVar(value="MVA")
        self.pfr_var = tk.StringVar(value="0.92")
        self.pf_type_var = tk.StringVar(value="Lagging")
        self.zload_var = tk.StringVar(value="250 + j105")
        self.zload_conn_var = tk.StringVar(value="wye")

        # Sending-End Network (Optional Transformer or Δ/Y)
        self.send_kind_var = tk.StringVar(value="none")
        self.send_v1_var = tk.StringVar(value="13.8")
        self.send_v2_var = tk.StringVar(value="230")
        self.send_vg_var = tk.StringVar(value="Δ-Y (+30°)")
        self.send_ztx_var = tk.StringVar(value="1.2 + j18")
        self.send_dw_conn_var = tk.StringVar(value="wye")
        self.send_dw_z_var = tk.StringVar(value="0 + j25")

        # Receiving-End Network (Optional Transformer or Δ/Y)
        self.recv_kind_var = tk.StringVar(value="none")
        self.recv_v1_var = tk.StringVar(value="230")
        self.recv_v2_var = tk.StringVar(value="69")
        self.recv_vg_var = tk.StringVar(value="Y-Δ (-30°)")
        self.recv_ztx_var = tk.StringVar(value="1.5 + j22")
        self.recv_dw_conn_var = tk.StringVar(value="wye")
        self.recv_dw_z_var = tk.StringVar(value="0 - j800")

        self._build_ui()
        self._update_load_mode_fields()
        self._update_end_net_visibility("send")
        self._update_end_net_visibility("recv")
        self.apply_theme(palette)
        self.compute(silent=True)

    def _build_ui(self) -> None:
        paned = ttk.PanedWindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=6, pady=6)

        # ── LEFT PANE: Scrollable Inputs ─────────────────────────────────────
        left_scroll = ScrollableFrame(paned, self._palette)
        self._left_scroll = left_scroll
        paned.add(left_scroll, weight=2)
        left = left_scroll.inner

        # 1. Line Model & Presets Card
        m_card = ttk.LabelFrame(left, text=" Transmission Line Model & Constants ", style="Card.TLabelframe", padding=8)
        m_card.pack(fill="x", padx=4, pady=(2, 6))

        ttk.Label(m_card, text="Preset:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=2)
        pr_cb = ttk.Combobox(
            m_card, textvariable=self.preset_var, state="readonly", values=list(LINE_PRESETS.keys()), width=30
        )
        pr_cb.grid(row=0, column=1, columnspan=2, sticky="ew", padx=4, pady=2)
        pr_cb.bind("<<ComboboxSelected>>", self._apply_preset)

        ttk.Label(m_card, text="Line Model:", style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        self._model_cb = ttk.Combobox(
            m_card, state="readonly", values=[c[0] for c in self.MODEL_CHOICES], width=30
        )
        self._model_cb.current(3)
        self._model_cb.grid(row=1, column=1, columnspan=2, sticky="ew", padx=4, pady=2)
        self._model_cb.bind("<<ComboboxSelected>>", self._on_model_selected)

        ttk.Label(m_card, text="Line Length:", style="Panel.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(m_card, textvariable=self.length_var, width=14, font=FONT_MONO).grid(row=2, column=1, sticky="ew", padx=4, pady=2)
        ttk.Combobox(m_card, textvariable=self.length_unit_var, values=["km", "mi"], state="readonly", width=6).grid(row=2, column=2, sticky="w")

        ttk.Label(m_card, text="Frequency f:", style="Panel.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(m_card, textvariable=self.freq_var, width=14, font=FONT_MONO).grid(row=3, column=1, sticky="ew", padx=4, pady=2)
        ttk.Label(m_card, text="Hz", style="Dim.TLabel").grid(row=3, column=2, sticky="w")

        for r_idx, (lbl, var, u_txt) in enumerate(
            [
                ("Resistance r:", self.r_km_var, "Ω/km"),
                ("Inductance L:", self.l_km_var, "mH/km"),
                ("Capacitance C:", self.c_km_var, "µF/km"),
                ("Conductance g:", self.g_km_var, "µS/km"),
            ],
            start=4,
        ):
            ttk.Label(m_card, text=lbl, style="Panel.TLabel").grid(row=r_idx, column=0, sticky="w", pady=2)
            ent = ttk.Entry(m_card, textvariable=var, width=14, font=FONT_MONO)
            ent.grid(row=r_idx, column=1, sticky="ew", padx=4, pady=2)
            ent.bind("<Return>", lambda _e: self.compute(silent=False))
            ttk.Label(m_card, text=u_txt, style="Dim.TLabel").grid(row=r_idx, column=2, sticky="w")
        m_card.columnconfigure(1, weight=1)

        # 2. Receiving-End Load Conditions Card
        r_card = ttk.LabelFrame(left, text=" Receiving-End Conditions (Known Load) ", style="Delta.TLabelframe", padding=8)
        r_card.pack(fill="x", padx=4, pady=(0, 6))

        ttk.Label(r_card, text="V_R (Line-Line):", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=2)
        ttk.Entry(r_card, textvariable=self.vr_var, width=14, font=FONT_MONO).grid(row=0, column=1, sticky="ew", padx=4, pady=2)
        ttk.Combobox(r_card, textvariable=self.vr_unit_var, values=["V", "kV"], state="readonly", width=6).grid(row=0, column=2, sticky="w")

        mode_row = ttk.Frame(r_card, style="Panel.TFrame")
        mode_row.grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 4))
        ttk.Radiobutton(mode_row, text="P_R + PF", variable=self.load_mode_var, value="power_pf", command=self._update_load_mode_fields).pack(side="left", padx=(0, 6))
        ttk.Radiobutton(mode_row, text="S_R + PF", variable=self.load_mode_var, value="apparent_pf", command=self._update_load_mode_fields).pack(side="left", padx=(0, 6))
        ttk.Radiobutton(mode_row, text="Load Z_L", variable=self.load_mode_var, value="impedance", command=self._update_load_mode_fields).pack(side="left")

        ttk.Label(r_card, text="Active Power P_R:", style="Panel.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        self.e_pr = ttk.Entry(r_card, textvariable=self.pr_var, width=14, font=FONT_MONO)
        self.e_pr.grid(row=2, column=1, sticky="ew", padx=4, pady=2)
        self.cb_pr = ttk.Combobox(r_card, textvariable=self.pr_unit_var, values=["W", "kW", "MW"], state="readonly", width=6)
        self.cb_pr.grid(row=2, column=2, sticky="w")

        ttk.Label(r_card, text="Apparent S_R:", style="Panel.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        self.e_sr = ttk.Entry(r_card, textvariable=self.sr_var, width=14, font=FONT_MONO)
        self.e_sr.grid(row=3, column=1, sticky="ew", padx=4, pady=2)
        self.cb_sr = ttk.Combobox(r_card, textvariable=self.sr_unit_var, values=["VA", "kVA", "MVA"], state="readonly", width=6)
        self.cb_sr.grid(row=3, column=2, sticky="w")

        ttk.Label(r_card, text="Power Factor PF:", style="Panel.TLabel").grid(row=4, column=0, sticky="w", pady=2)
        self.e_pf = ttk.Entry(r_card, textvariable=self.pfr_var, width=14, font=FONT_MONO)
        self.e_pf.grid(row=4, column=1, sticky="ew", padx=4, pady=2)
        self.cb_pft = ttk.Combobox(r_card, textvariable=self.pf_type_var, values=["Lagging", "Leading", "Unity"], state="readonly", width=8)
        self.cb_pft.grid(row=4, column=2, sticky="w")

        ttk.Label(r_card, text="Load Impedance:", style="Panel.TLabel").grid(row=5, column=0, sticky="w", pady=2)
        self.e_zl = ttk.Entry(r_card, textvariable=self.zload_var, width=14, font=FONT_MONO)
        self.e_zl.grid(row=5, column=1, sticky="ew", padx=4, pady=2)
        self.cb_zlc = ttk.Combobox(r_card, textvariable=self.zload_conn_var, values=["wye", "delta"], state="readonly", width=6)
        self.cb_zlc.grid(row=5, column=2, sticky="w")
        r_card.columnconfigure(1, weight=1)

        # 3. Optional End Networks (Sending & Receiving Transformers / Δ-Y)
        end_card = ttk.LabelFrame(left, text=" Optional End Networks (Transformers / Δ-Y) ", style="Wye.TLabelframe", padding=6)
        end_card.pack(fill="x", padx=4, pady=(0, 6))

        end_nb = ttk.Notebook(end_card)
        end_nb.pack(fill="x")
        self._send_tab = ttk.Frame(end_nb, style="Panel.TFrame", padding=6)
        self._recv_tab = ttk.Frame(end_nb, style="Panel.TFrame", padding=6)
        end_nb.add(self._send_tab, text=" Sending End ")
        end_nb.add(self._recv_tab, text=" Receiving End ")

        self._build_end_network_panel(self._send_tab, "send")
        self._build_end_network_panel(self._recv_tab, "recv")

        # Compute Button
        ttk.Button(
            left,
            text="Compute Sending End (Recv → Send)",
            style="Accent.TButton",
            command=lambda: self.compute(silent=False),
        ).pack(fill="x", padx=4, pady=6)

        # ── RIGHT PANE: KPIs + Visual Profile / ABCD Table / Step-by-Step ────
        right = ttk.Frame(paned, style="TFrame")
        paned.add(right, weight=3)

        kpi_top = ttk.Frame(right, style="TFrame")
        kpi_top.pack(fill="x", padx=4, pady=(2, 4))
        self.kpi_vs = KPICard(kpi_top, "SENDING VOLTAGE V_S (LL)", "—", "", "accent", self._palette)
        self.kpi_is = KPICard(kpi_top, "SENDING CURRENT I_S", "—", "", "delta", self._palette)
        self.kpi_ps = KPICard(kpi_top, "SENDING POWER S_S", "—", "", "wye", self._palette)
        for c in (self.kpi_vs, self.kpi_is, self.kpi_ps):
            c.pack(side="left", fill="x", expand=True, padx=3)

        kpi_bot = ttk.Frame(right, style="TFrame")
        kpi_bot.pack(fill="x", padx=4, pady=(0, 6))
        self.kpi_vr = KPICard(kpi_bot, "VOLTAGE REGULATION", "—", "", "warn", self._palette)
        self.kpi_eff = KPICard(kpi_bot, "EFFICIENCY & LOSSES", "—", "", "ok", self._palette)
        self.kpi_sil = KPICard(kpi_bot, "SURGE IMPEDANCE LOADING", "—", "", "accent", self._palette)
        for c in (self.kpi_vr, self.kpi_eff, self.kpi_sil):
            c.pack(side="left", fill="x", expand=True, padx=3)

        sub_nb = ttk.Notebook(right)
        sub_nb.pack(fill="both", expand=True, padx=4, pady=(0, 2))

        # Sub-tab 1: Visual Schematic + Voltage/Current Profile
        prof_tab = ttk.Frame(sub_nb, style="Panel.TFrame")
        sub_nb.add(prof_tab, text="  Line Schematic & V/I Profile  ")

        self.fig = Figure(figsize=(7.0, 5.2), dpi=100)
        gs = self.fig.add_gridspec(2, 1, height_ratios=[1.05, 2.25], hspace=0.35)
        self.ax_sld = self.fig.add_subplot(gs[0])
        self.ax_prof = self.fig.add_subplot(gs[1])
        self.ax_prof_i = self.ax_prof.twinx()

        self.canvas = FigureCanvasTkAgg(self.fig, master=prof_tab)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        tb_frame = ttk.Frame(prof_tab, style="Panel.TFrame")
        tb_frame.pack(fill="x")
        self.toolbar = NavigationToolbar2Tk(self.canvas, tb_frame)
        self.toolbar.update()

        # Sub-tab 2: ABCD & Bus Summary Table
        tbl_tab = ttk.Frame(sub_nb, style="Panel.TFrame")
        sub_nb.add(tbl_tab, text="  ABCD & Bus Table  ")
        self.abcd_table = SummaryTable(
            tbl_tab,
            columns=[
                ("param", "Parameter / Bus", 210),
                ("primary", "Primary / Rectangular", 220),
                ("secondary", "Polar / Secondary", 190),
            ],
            height=15,
        )
        self.abcd_table.pack(fill="both", expand=True, padx=6, pady=6)

        # Sub-tab 3: Step-by-Step Solution
        sol_tab = ttk.Frame(sub_nb, style="Panel.TFrame")
        sub_nb.add(sol_tab, text="  Step-by-Step Solution  ")
        self.solution = SolutionViewer(sol_tab, self._palette, title="Transmission Line Calculation Report")
        self.solution.pack(fill="both", expand=True)

    def _build_end_network_panel(self, parent, side: str) -> None:
        kind_var = self.send_kind_var if side == "send" else self.recv_kind_var
        v1_var = self.send_v1_var if side == "send" else self.recv_v1_var
        v2_var = self.send_v2_var if side == "send" else self.recv_v2_var
        vg_var = self.send_vg_var if side == "send" else self.recv_vg_var
        ztx_var = self.send_ztx_var if side == "send" else self.recv_ztx_var
        dwc_var = self.send_dw_conn_var if side == "send" else self.recv_dw_conn_var
        dwz_var = self.send_dw_z_var if side == "send" else self.recv_dw_z_var

        ttk.Label(parent, text="Network Type:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=2)
        cb = ttk.Combobox(parent, state="readonly", values=[c[0] for c in self.END_NET_CHOICES], width=28)
        cb.current(0)
        cb.grid(row=0, column=1, columnspan=2, sticky="ew", padx=4, pady=2)
        cb.bind("<<ComboboxSelected>>", lambda _e, s=side, c=cb: self._on_end_kind_selected(s, c))
        setattr(self, f"_{side}_kind_cb", cb)

        # Transformer sub-frame
        tx_f = ttk.Frame(parent, style="Panel.TFrame")
        tx_f.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(4, 0))
        v1_lbl = "Source-Side V1 (kV):" if side == "send" else "Line-Side V1 (kV):"
        v2_lbl = "Line-Side V2 (kV):" if side == "send" else "Load-Side V2 (kV):"
        ttk.Label(tx_f, text=v1_lbl, style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=2)
        ttk.Entry(tx_f, textvariable=v1_var, width=10, font=FONT_MONO).grid(row=0, column=1, sticky="ew", padx=4)
        ttk.Label(tx_f, text=v2_lbl, style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(tx_f, textvariable=v2_var, width=10, font=FONT_MONO).grid(row=1, column=1, sticky="ew", padx=4)
        ttk.Label(tx_f, text="Vector Group:", style="Panel.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Combobox(
            tx_f,
            textvariable=vg_var,
            state="readonly",
            values=["Y-Y (0°)", "Δ-Δ (0°)", "Δ-Y (+30°)", "Y-Δ (-30°)"],
            width=14,
        ).grid(row=2, column=1, sticky="ew", padx=4)
        ttk.Label(tx_f, text="Z_tx (Line side Ω):", style="Panel.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(tx_f, textvariable=ztx_var, width=14, font=FONT_MONO).grid(row=3, column=1, sticky="ew", padx=4)
        tx_f.columnconfigure(1, weight=1)
        setattr(self, f"_{side}_tx_frame", tx_f)

        # Delta/Wye network sub-frame
        dw_f = ttk.Frame(parent, style="Panel.TFrame")
        dw_f.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(4, 0))
        ttk.Label(dw_f, text="Connection:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=2)
        ttk.Combobox(dw_f, textvariable=dwc_var, state="readonly", values=["wye", "delta"], width=10).grid(row=0, column=1, sticky="w", padx=4)
        ttk.Label(dw_f, text="Branch Z (Ω):", style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(dw_f, textvariable=dwz_var, width=16, font=FONT_MONO).grid(row=1, column=1, sticky="ew", padx=4)
        ttk.Button(
            dw_f,
            text="Import from Δ↔Y Tab",
            command=lambda s=side: self._import_dw_to_end(s),
        ).grid(row=2, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        dw_f.columnconfigure(1, weight=1)
        setattr(self, f"_{side}_dw_frame", dw_f)

        parent.columnconfigure(1, weight=1)

    def _on_model_selected(self, _event=None) -> None:
        idx = self._model_cb.current()
        if 0 <= idx < len(self.MODEL_CHOICES):
            self.model_var.set(self.MODEL_CHOICES[idx][1])
        self.compute(silent=True)

    def _on_end_kind_selected(self, side: str, cb: ttk.Combobox) -> None:
        idx = cb.current()
        kind = self.END_NET_CHOICES[idx][1] if 0 <= idx < len(self.END_NET_CHOICES) else "none"
        (self.send_kind_var if side == "send" else self.recv_kind_var).set(kind)
        self._update_end_net_visibility(side)
        self.compute(silent=True)

    def _update_end_net_visibility(self, side: str) -> None:
        kind = (self.send_kind_var if side == "send" else self.recv_kind_var).get()
        tx_f = getattr(self, f"_{side}_tx_frame")
        dw_f = getattr(self, f"_{side}_dw_frame")
        tx_f.grid_remove()
        dw_f.grid_remove()
        if kind == "transformer":
            tx_f.grid()
        elif kind in ("dw_series", "dw_shunt"):
            dw_f.grid()

    def _update_load_mode_fields(self) -> None:
        lm = self.load_mode_var.get()
        self.e_pr.configure(state="normal" if lm == "power_pf" else "disabled")
        self.e_sr.configure(state="normal" if lm == "apparent_pf" else "disabled")
        self.e_pf.configure(state="normal" if lm in ("power_pf", "apparent_pf") else "disabled")
        self.e_zl.configure(state="normal" if lm == "impedance" else "disabled")

    def _apply_preset(self, _event=None) -> None:
        data = LINE_PRESETS.get(self.preset_var.get())
        if not data:
            return
        self.model_var.set(data["model"])
        for idx, (_, code) in enumerate(self.MODEL_CHOICES):
            if code == data["model"]:
                self._model_cb.current(idx)
                break
        self.length_var.set(str(data["length_km"]))
        self.length_unit_var.set("km")
        self.freq_var.set(str(data["freq_hz"]))
        self.r_km_var.set(str(data["r_ohm_km"]))
        self.l_km_var.set(str(data["l_mh_km"]))
        self.c_km_var.set(str(data["c_uf_km"]))
        self.g_km_var.set(str(data["g_us_km"]))
        self.load_mode_var.set("power_pf")
        self.vr_var.set(str(data["vr_ll_kv"]))
        self.vr_unit_var.set("kV")
        self.pr_var.set(str(data["pr_mw"]))
        self.pr_unit_var.set("MW")
        self.pfr_var.set(str(data["pf_r"]))
        self.pf_type_var.set(data["pf_type"])
        self._update_load_mode_fields()
        self.compute(silent=True)

    def import_delta_wye_result(self, dw: DeltaWyeResult, side: str = "recv") -> None:
        """Insert a Delta/Wye branch impedance into the Receiving (or Sending) end network."""
        if side == "send":
            self.send_kind_var.set("dw_series")
            self._send_kind_cb.current(2)
            self.send_dw_conn_var.set("wye")
            self.send_dw_z_var.set(format_rect(dw.za_si, 3))
            self._update_end_net_visibility("send")
        else:
            self.recv_kind_var.set("dw_series")
            self._recv_kind_cb.current(2)
            self.recv_dw_conn_var.set("wye")
            self.recv_dw_z_var.set(format_rect(dw.za_si, 3))
            self._update_end_net_visibility("recv")
        self.compute(silent=False)

    def _import_dw_to_end(self, side: str) -> None:
        if not self._get_latest_dw:
            return
        dw = self._get_latest_dw()
        if dw is None:
            messagebox.showinfo("No Δ↔Y Result", "Run a calculation in the Delta ↔ Wye tab first.")
            return
        self.import_delta_wye_result(dw, side=side)

    def _parse_end_config(self, side: str) -> EndNetworkConfig:
        kind = (self.send_kind_var if side == "send" else self.recv_kind_var).get()
        if kind == "none":
            return EndNetworkConfig(kind="none", label="Direct Connection")

        if kind == "transformer":
            v1 = float((self.send_v1_var if side == "send" else self.recv_v1_var).get())
            v2 = float((self.send_v2_var if side == "send" else self.recv_v2_var).get())
            vg_str = (self.send_vg_var if side == "send" else self.recv_vg_var).get()
            shift = 30.0 if "+30" in vg_str else (-30.0 if "-30" in vg_str else 0.0)
            vg_short = vg_str.split(" ")[0]
            ztx = parse_complex((self.send_ztx_var if side == "send" else self.recv_ztx_var).get(), "Transformer Z_tx")
            return EndNetworkConfig(
                kind="transformer",
                label=f"Tx {v1:g}/{v2:g} kV ({vg_short})",
                v_primary_kv=v1,
                v_secondary_kv=v2,
                vector_group=vg_short,
                phase_shift_deg=shift,
                z_tx_ohm_line_side=ztx,
            )

        conn = (self.send_dw_conn_var if side == "send" else self.recv_dw_conn_var).get()
        z_dw = parse_complex((self.send_dw_z_var if side == "send" else self.recv_dw_z_var).get(), "End Network Z")
        tag = "Series" if kind == "dw_series" else "Shunt"
        return EndNetworkConfig(
            kind=kind,
            label=f"{conn.upper()} {tag} ({format_rect(z_dw, 2)} Ω)",
            dw_connection=conn,
            dw_z_ohm=z_dw,
        )

    def compute(self, silent: bool = False) -> None:
        try:
            length_km = float(to_si(float(self.length_var.get()), self.length_unit_var.get(), "length"))
            freq_hz = float(self.freq_var.get())
            r_km = float(self.r_km_var.get())
            l_km = float(self.l_km_var.get())
            c_km = float(self.c_km_var.get())
            g_km = float(self.g_km_var.get())

            vr_v = float(to_si(float(self.vr_var.get()), self.vr_unit_var.get(), "voltage"))
            lm = self.load_mode_var.get()
            pr_w = float(to_si(float(self.pr_var.get()), self.pr_unit_var.get(), "active_power")) if lm == "power_pf" else 0.0
            sr_va = float(to_si(float(self.sr_var.get()), self.sr_unit_var.get(), "apparent_power")) if lm == "apparent_pf" else 0.0
            pf_r = float(self.pfr_var.get()) if lm in ("power_pf", "apparent_pf") else 1.0
            zl = parse_complex(self.zload_var.get(), "Load Impedance Z_L") if lm == "impedance" else (100 + 0j)

            send_cfg = self._parse_end_config("send")
            recv_cfg = self._parse_end_config("recv")

            res = simulate_transmission_line(
                length_km=length_km,
                frequency_hz=freq_hz,
                r_ohm_km=r_km,
                l_mh_km=l_km,
                c_uf_km=c_km,
                g_us_km=g_km,
                model=self.model_var.get(),
                vr_ll_v=vr_v,
                load_mode=lm,
                pr_3ph_w=pr_w,
                sr_3ph_va=sr_va,
                pf_r=pf_r,
                pf_type=self.pf_type_var.get(),
                z_load_ohm=zl,
                z_load_connection=self.zload_conn_var.get(),
                send_net=send_cfg,
                recv_net=recv_cfg,
            )
            self.latest_result = res
            self._update_display(res)

        except Exception as exc:
            if not silent:
                messagebox.showerror("Transmission Line Simulation Error", str(exc))

    def _update_display(self, res: TransmissionLineResult) -> None:
        has_send = res.send_net.kind != "none"
        top_bus = res.bus_source if has_send else res.bus_line_send

        self.kpi_vs.set_value(
            f"{top_bus.v_ll_mag/1e3:.3f} kV ∠{top_bus.v_angle_deg:.2f}°",
            f"Line Send: {res.bus_line_send.v_ll_mag/1e3:.2f} kV (δ={res.power_angle_deg:.2f}°)",
        )
        self.kpi_is.set_value(
            f"{top_bus.i_mag:.2f} A ∠{top_bus.i_angle_deg:.2f}°",
            f"Recv I_R: {res.bus_load.i_mag:.2f} A",
        )
        self.kpi_ps.set_value(
            f"{top_bus.p_3ph_w/1e6:.3f} MW",
            f"Q={top_bus.q_3ph_var/1e6:+.2f} Mvar | PF={top_bus.pf:.4f} {top_bus.pf_type}",
        )

        ferr_tag = "FERRANTI EFFECT!" if res.ferranti_detected else f"V_NL={res.v_nl_line_ll_kv:.2f} kV"
        self.kpi_vr.set_value(f"{res.vr_line_pct:+.2f} %", ferr_tag)
        self.kpi_eff.set_value(
            f"{res.efficiency_line_pct:.2f} %",
            f"Loss: {format_eng(res.p_loss_line_w, 'W', 2)}",
        )
        sil_val = f"{res.sil_mw:.1f} MW" if res.sil_mw > 0 else "N/A"
        zc_val = f"|Zc|={abs(res.zc):.1f} Ω • {res.sil_ratio:.2f}× SIL" if math.isfinite(abs(res.zc)) else "Short Line"
        self.kpi_sil.set_value(sil_val, zc_val)

        self.abcd_table.set_rows(res.summary_rows)
        self.solution.set_text(res.steps_text)
        self._draw_visuals(res)

    def _draw_visuals(self, res: TransmissionLineResult) -> None:
        pal = self._palette
        self.ax_sld.clear()
        self.ax_prof.clear()
        self.ax_prof_i.clear()

        # ── TOP PANEL: Annotated Single-Line Transmission Diagram ────────────
        ax = self.ax_sld
        ax.set_facecolor(pal.plot_ax_bg)
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 3.2)
        ax.axis("off")

        # Main busbar line
        ax.plot([0.9, 9.1], [1.65, 1.65], color=pal.accent, lw=2.5, zorder=1)

        # Source Generator circle (left)
        gen = Circle((0.75, 1.65), 0.40, facecolor=pal.panel, edgecolor=pal.ok, lw=2.2, zorder=3)
        ax.add_patch(gen)
        ax.text(0.75, 1.65, "G\n~", ha="center", va="center", color=pal.ok, fontsize=8.5, fontweight="bold", zorder=4)
        ax.text(
            0.75, 2.55,
            f"SEND SRC\n{res.bus_source.v_ll_mag/1e3:.2f} kV\n{res.bus_source.p_3ph_w/1e6:.1f} MW",
            ha="center", va="center", color=pal.plot_fg, fontsize=7.5, fontweight="bold",
        )
        ax.text(
            0.75, 0.55,
            f"I={res.bus_source.i_mag:.1f} A\nPF={res.bus_source.pf:.3f}",
            ha="center", va="center", color=pal.fg_dim, fontsize=7.0,
        )

        # Sending End Network block
        if res.send_net.kind != "none":
            sb = FancyBboxPatch((1.55, 1.25), 1.45, 0.80, boxstyle="round,pad=0.06", facecolor=pal.panel, edgecolor=pal.wye, lw=1.8, zorder=3)
            ax.add_patch(sb)
            ax.text(2.275, 1.65, res.send_net.label[:18], ha="center", va="center", color=pal.wye, fontsize=7.0, fontweight="bold", zorder=4)
        else:
            ax.plot([2.25, 2.25], [1.38, 1.92], color=pal.gold, lw=3.0, zorder=3)
            ax.text(2.25, 1.05, "Bus S", ha="center", color=pal.fg_dim, fontsize=7.0)

        # Transmission Line central block
        lb = FancyBboxPatch((3.45, 1.12), 3.10, 1.06, boxstyle="round,pad=0.08", facecolor=pal.panel, edgecolor=pal.accent, lw=2.2, zorder=3)
        ax.add_patch(lb)
        ax.text(
            5.0, 1.82,
            f"{res.model_display.split('—')[-1].strip()} ({res.length_km:.0f} km)",
            ha="center", va="center", color=pal.accent, fontsize=8.0, fontweight="bold", zorder=4,
        )
        ax.text(
            5.0, 1.40,
            f"Z={format_rect(res.z_total, 1)} Ω   |   η={res.efficiency_line_pct:.1f}%   |   VR={res.vr_line_pct:+.2f}%",
            ha="center", va="center", color=pal.plot_fg, fontsize=7.0, zorder=4,
        )
        ax.text(
            5.0, 2.65,
            f"V_S(line)={res.bus_line_send.v_ll_mag/1e3:.2f} kV  ──▶  V_R(line)={res.bus_line_recv.v_ll_mag/1e3:.2f} kV   (δ={res.power_angle_deg:.2f}°)",
            ha="center", va="center", color=pal.gold if pal.name == "dark" else pal.accent, fontsize=7.8, fontweight="bold",
        )
        ax.text(
            5.0, 0.52,
            f"P_loss = {format_eng(res.p_loss_line_w, 'W', 2)}   |   SIL = {res.sil_mw:.1f} MW ({res.sil_ratio:.2f}×)",
            ha="center", va="center", color=pal.fg_dim, fontsize=7.2,
        )

        # Receiving End Network block
        if res.recv_net.kind != "none":
            rb = FancyBboxPatch((7.0, 1.25), 1.45, 0.80, boxstyle="round,pad=0.06", facecolor=pal.panel, edgecolor=pal.wye, lw=1.8, zorder=3)
            ax.add_patch(rb)
            ax.text(7.725, 1.65, res.recv_net.label[:18], ha="center", va="center", color=pal.wye, fontsize=7.0, fontweight="bold", zorder=4)
        else:
            ax.plot([7.75, 7.75], [1.38, 1.92], color=pal.gold, lw=3.0, zorder=3)
            ax.text(7.75, 1.05, "Bus R", ha="center", color=pal.fg_dim, fontsize=7.0)

        # Receiving Load Box (right)
        ld = FancyBboxPatch((8.85, 1.25), 0.90, 0.80, boxstyle="round,pad=0.05", facecolor=pal.panel, edgecolor=pal.delta, lw=2.2, zorder=3)
        ax.add_patch(ld)
        ax.text(9.30, 1.65, "LOAD", ha="center", va="center", color=pal.delta, fontsize=8.0, fontweight="bold", zorder=4)
        ax.text(
            9.25, 2.55,
            f"RECV LOAD\n{res.bus_load.v_ll_mag/1e3:.2f} kV\n{res.bus_load.p_3ph_w/1e6:.1f} MW",
            ha="center", va="center", color=pal.plot_fg, fontsize=7.5, fontweight="bold",
        )
        ax.text(
            9.25, 0.55,
            f"I={res.bus_load.i_mag:.1f} A\nPF={res.bus_load.pf:.3f} {res.bus_load.pf_type[:3]}",
            ha="center", va="center", color=pal.fg_dim, fontsize=7.0,
        )

        # ── BOTTOM PANEL: Continuous Voltage & Current Profile along Line ────
        ax_v = self.ax_prof
        ax_i = self.ax_prof_i

        l1, = ax_v.plot(res.x_km, res.v_profile_kv, color="#38bdf8", lw=2.4, label="|V_LL(x)| [kV]")
        ax_v.fill_between(res.x_km, res.v_profile_kv, np.min(res.v_profile_kv) * 0.995, color="#38bdf8", alpha=0.08)
        ax_v.set_xlabel("Distance from Sending End x [km]   (0 = Sending End  →  L = Receiving End)", fontsize=8.5)
        ax_v.set_ylabel("Line-to-Line Voltage |V_LL| [kV]", color="#38bdf8", fontsize=8.5)
        ax_v.set_title("Voltage & Current Profile Along Transmission Line", fontsize=9.5, fontweight="bold")

        l2, = ax_i.plot(res.x_km, res.i_profile_a, color="#fb923c", lw=2.0, ls="--", label="Line Current |I(x)| [A]")
        ax_i.set_ylabel("Line Current |I| [A]", color="#fb923c", fontsize=8.5)

        style_matplotlib_figure(self.fig, [ax_v], pal)
        ax_i.tick_params(axis="y", colors="#fb923c", labelsize=8)
        ax_v.tick_params(axis="y", colors="#38bdf8", labelsize=8)
        ax_i.spines["right"].set_color("#fb923c")
        ax_i.spines["left"].set_color("#38bdf8")
        ax_i.spines["top"].set_color(pal.border)
        ax_i.spines["bottom"].set_color(pal.border)
        ax_i.grid(False)

        # Annotate endpoints
        ax_v.scatter([0, res.length_km], [res.v_profile_kv[0], res.v_profile_kv[-1]], color="#38bdf8", s=28, zorder=5)
        ax_i.scatter([0, res.length_km], [res.i_profile_a[0], res.i_profile_a[-1]], color="#fb923c", s=28, zorder=5)

        lines = [l1, l2]
        labels = [l.get_label() for l in lines]
        leg = ax_v.legend(lines, labels, loc="best", fontsize=8, frameon=True, facecolor=pal.panel, edgecolor=pal.border)
        for txt in leg.get_texts():
            txt.set_color(pal.plot_fg)

        self.fig.patch.set_facecolor(pal.plot_bg)
        self.fig.subplots_adjust(left=0.10, right=0.89, top=0.96, bottom=0.11, hspace=0.32)
        self.canvas.draw_idle()

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._left_scroll.apply_theme(palette)
        self.solution.apply_theme(palette)
        for card in (self.kpi_vs, self.kpi_is, self.kpi_ps, self.kpi_vr, self.kpi_eff, self.kpi_sil):
            card.apply_theme(palette)
        if self.latest_result is not None:
            self._draw_visuals(self.latest_result)

    def get_state(self) -> Dict[str, Any]:
        return {
            "model": self.model_var.get(),
            "length": self.length_var.get(), "length_unit": self.length_unit_var.get(),
            "freq": self.freq_var.get(),
            "r_km": self.r_km_var.get(), "l_km": self.l_km_var.get(),
            "c_km": self.c_km_var.get(), "g_km": self.g_km_var.get(),
            "load_mode": self.load_mode_var.get(),
            "vr": self.vr_var.get(), "vr_unit": self.vr_unit_var.get(),
            "pr": self.pr_var.get(), "pr_unit": self.pr_unit_var.get(),
            "sr": self.sr_var.get(), "sr_unit": self.sr_unit_var.get(),
            "pfr": self.pfr_var.get(), "pf_type": self.pf_type_var.get(),
            "zload": self.zload_var.get(), "zload_conn": self.zload_conn_var.get(),
            "send_kind": self.send_kind_var.get(), "send_v1": self.send_v1_var.get(),
            "send_v2": self.send_v2_var.get(), "send_vg": self.send_vg_var.get(),
            "send_ztx": self.send_ztx_var.get(), "send_dw_conn": self.send_dw_conn_var.get(),
            "send_dw_z": self.send_dw_z_var.get(),
            "recv_kind": self.recv_kind_var.get(), "recv_v1": self.recv_v1_var.get(),
            "recv_v2": self.recv_v2_var.get(), "recv_vg": self.recv_vg_var.get(),
            "recv_ztx": self.recv_ztx_var.get(), "recv_dw_conn": self.recv_dw_conn_var.get(),
            "recv_dw_z": self.recv_dw_z_var.get(),
        }

    def set_state(self, state: Dict[str, Any]) -> None:
        m = state.get("model", "long_exact")
        self.model_var.set(m)
        for idx, (_, code) in enumerate(self.MODEL_CHOICES):
            if code == m:
                self._model_cb.current(idx)
                break
        for attr, key in [
            ("length_var", "length"), ("length_unit_var", "length_unit"), ("freq_var", "freq"),
            ("r_km_var", "r_km"), ("l_km_var", "l_km"), ("c_km_var", "c_km"), ("g_km_var", "g_km"),
            ("load_mode_var", "load_mode"), ("vr_var", "vr"), ("vr_unit_var", "vr_unit"),
            ("pr_var", "pr"), ("pr_unit_var", "pr_unit"), ("sr_var", "sr"), ("sr_unit_var", "sr_unit"),
            ("pfr_var", "pfr"), ("pf_type_var", "pf_type"), ("zload_var", "zload"), ("zload_conn_var", "zload_conn"),
            ("send_kind_var", "send_kind"), ("send_v1_var", "send_v1"), ("send_v2_var", "send_v2"),
            ("send_vg_var", "send_vg"), ("send_ztx_var", "send_ztx"), ("send_dw_conn_var", "send_dw_conn"),
            ("send_dw_z_var", "send_dw_z"),
            ("recv_kind_var", "recv_kind"), ("recv_v1_var", "recv_v1"), ("recv_v2_var", "recv_v2"),
            ("recv_vg_var", "recv_vg"), ("recv_ztx_var", "recv_ztx"), ("recv_dw_conn_var", "recv_dw_conn"),
            ("recv_dw_z_var", "recv_dw_z"),
        ]:
            if key in state:
                getattr(self, attr).set(state[key])

        for side, var in (("send", self.send_kind_var), ("recv", self.recv_kind_var)):
            cb = getattr(self, f"_{side}_kind_cb")
            for idx, (_, code) in enumerate(self.END_NET_CHOICES):
                if code == var.get():
                    cb.current(idx)
                    break
            self._update_end_net_visibility(side)
        self._update_load_mode_fields()
        self.compute(silent=True)

    def get_export_data(self):
        res = self.latest_result
        if res is None:
            return "Transmission Line Simulator", [], "", []
        return "Transmission Line Simulation Report", res.summary_rows, res.steps_text, [self.fig]
