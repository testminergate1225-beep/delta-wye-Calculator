"""Tab 2: Advanced AC/DC Circuit Analysis, Phasor Diagram & Power Calculations."""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, Dict, Optional

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
import numpy as np

from ..core.circuit_analysis import (
    CircuitAnalysisResult,
    analyze_bridge_network,
    analyze_series_parallel_with_dw,
    analyze_three_phase_network,
)
from ..core.complex_math import format_polar, format_rect, parse_complex, to_polar
from ..core.delta_wye import DeltaWyeResult
from ..core.units import format_eng, get_units, to_si
from ..utils.theme import FONT_MONO, FONT_SMALL, ThemePalette, style_matplotlib_figure
from .widgets import KPICard, ScrollableFrame, SolutionViewer, SummaryTable


class CircuitAnalysisTab(ttk.Frame):
    """AC/DC Circuit Analysis integrated with Delta/Wye networks + Phasor Diagram."""

    def __init__(
        self,
        parent,
        palette: ThemePalette,
        get_latest_dw: Optional[Callable[[], Optional[DeltaWyeResult]]] = None,
    ):
        super().__init__(parent, style="TFrame")
        self._palette = palette
        self._get_latest_dw = get_latest_dw
        self.latest_result: Optional[CircuitAnalysisResult] = None

        # Top configuration vars
        self.topology_var = tk.StringVar(value="bridge")
        self.mode_var = tk.StringVar(value="AC")
        self.freq_var = tk.StringVar(value="60")
        self.freq_unit_var = tk.StringVar(value="Hz")
        self.vs_var = tk.StringVar(value="120∠0")
        self.vs_unit_var = tk.StringVar(value="V")
        self.target_pf_var = tk.StringVar(value="0.95")

        # Bridge vars
        self.b_zser_var = tk.StringVar(value="2 + j1")
        self.b_z1_var = tk.StringVar(value="10 + j5")
        self.b_z2_var = tk.StringVar(value="12 + j8")
        self.b_z3_var = tk.StringVar(value="15 - j4")
        self.b_z4_var = tk.StringVar(value="20 + j6")
        self.b_z5_var = tk.StringVar(value="8 + j3")

        # Series-Parallel w/ Δ/Y vars
        self.sp_zser_var = tk.StringVar(value="2 + j1.5")
        self.sp_zsh_var = tk.StringVar(value="40 - j15")
        self.sp_net_type_var = tk.StringVar(value="delta")
        self.sp_z1_var = tk.StringVar(value="12 + j9")
        self.sp_z2_var = tk.StringVar(value="15 + j12")
        self.sp_z3_var = tk.StringVar(value="18 - j6")

        # 3-Phase vars
        self.tp_vll_var = tk.StringVar(value="480")
        self.tp_vll_unit_var = tk.StringVar(value="V")
        self.tp_zline_var = tk.StringVar(value="0.4 + j0.8")
        self.tp_conn_var = tk.StringVar(value="delta")
        self.tp_four_wire_var = tk.BooleanVar(value=False)
        self.tp_z1_var = tk.StringVar(value="24 + j18")
        self.tp_z2_var = tk.StringVar(value="24 + j18")
        self.tp_z3_var = tk.StringVar(value="24 + j18")

        self._build_ui()
        self._switch_topology_panel()
        self.apply_theme(palette)
        self.compute(silent=True)

    def _build_ui(self) -> None:
        paned = ttk.PanedWindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=6, pady=6)

        # ── LEFT PANE: Controls ──────────────────────────────────────────────
        left_scroll = ScrollableFrame(paned, self._palette)
        self._left_scroll = left_scroll
        paned.add(left_scroll, weight=2)
        left = left_scroll.inner

        # Topology & Mode Card
        top_card = ttk.LabelFrame(left, text=" Circuit Configuration ", style="Card.TLabelframe", padding=8)
        top_card.pack(fill="x", padx=4, pady=(2, 6))

        ttk.Label(top_card, text="Topology:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=2)
        topo_cb = ttk.Combobox(
            top_card,
            state="readonly",
            values=[
                "Unbalanced Bridge (Δ → Y Reduction)",
                "Series-Parallel + Δ/Y Subnetwork",
                "3-Phase System (Line + Δ/Y Load)",
            ],
            width=32,
        )
        topo_cb.current(0)
        topo_cb.grid(row=0, column=1, columnspan=2, sticky="ew", padx=4, pady=2)
        self._topo_cb = topo_cb
        self._topo_map = {
            0: "bridge",
            1: "series_parallel",
            2: "three_phase",
        }
        topo_cb.bind("<<ComboboxSelected>>", self._on_topo_selected)

        ttk.Label(top_card, text="Analysis Mode:", style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=3)
        mode_box = ttk.Frame(top_card, style="Panel.TFrame")
        mode_box.grid(row=1, column=1, columnspan=2, sticky="w", padx=4)
        ttk.Radiobutton(mode_box, text="AC (Phasor)", variable=self.mode_var, value="AC", command=self._on_mode_change).pack(side="left", padx=(0, 10))
        ttk.Radiobutton(mode_box, text="DC (Resistive)", variable=self.mode_var, value="DC", command=self._on_mode_change).pack(side="left")

        ttk.Label(top_card, text="Frequency:", style="Panel.TLabel").grid(row=2, column=0, sticky="w", pady=3)
        self.freq_entry = ttk.Entry(top_card, textvariable=self.freq_var, width=12, font=FONT_MONO)
        self.freq_entry.grid(row=2, column=1, sticky="ew", padx=4, pady=3)
        self.freq_unit_cb = ttk.Combobox(top_card, textvariable=self.freq_unit_var, values=get_units("frequency"), state="readonly", width=6)
        self.freq_unit_cb.grid(row=2, column=2, sticky="w", pady=3)

        ttk.Label(top_card, text="Target PF (PFC):", style="Panel.TLabel").grid(row=3, column=0, sticky="w", pady=3)
        ttk.Entry(top_card, textvariable=self.target_pf_var, width=12, font=FONT_MONO).grid(row=3, column=1, sticky="ew", padx=4, pady=3)
        ttk.Label(top_card, text="lag (0–1)", style="Dim.TLabel").grid(row=3, column=2, sticky="w")
        top_card.columnconfigure(1, weight=1)

        # Dynamic Parameters Container
        self.param_holder = ttk.Frame(left, style="TFrame")
        self.param_holder.pack(fill="x", padx=4, pady=(0, 6))

        self._build_bridge_panel()
        self._build_sp_panel()
        self._build_3ph_panel()

        # Action Bar
        act_card = ttk.Frame(left, style="TFrame")
        act_card.pack(fill="x", padx=4, pady=4)
        ttk.Button(
            act_card,
            text="Analyze Circuit",
            style="Accent.TButton",
            command=lambda: self.compute(silent=False),
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))
        ttk.Button(
            act_card,
            text="Import Δ/Y Values",
            command=self._import_from_dw,
        ).pack(side="left", fill="x", expand=True, padx=(4, 0))

        # ── RIGHT PANE: KPIs + Notebook (Phasor Plot / Branch Table / Steps) ──
        right = ttk.Frame(paned, style="TFrame")
        paned.add(right, weight=3)

        kpi_grid = ttk.Frame(right, style="TFrame")
        kpi_grid.pack(fill="x", padx=4, pady=(2, 6))
        self.kpi_zeq = KPICard(kpi_grid, "EQUIVALENT Z_eq", "—", "", "accent", self._palette)
        self.kpi_is = KPICard(kpi_grid, "SOURCE CURRENT I_s", "—", "", "delta", self._palette)
        self.kpi_pq = KPICard(kpi_grid, "POWER (P / Q / |S|)", "—", "", "ok", self._palette)
        self.kpi_pf = KPICard(kpi_grid, "POWER FACTOR & PFC", "—", "", "wye", self._palette)
        for card in (self.kpi_zeq, self.kpi_is, self.kpi_pq, self.kpi_pf):
            card.pack(side="left", fill="x", expand=True, padx=3)

        sub_nb = ttk.Notebook(right)
        sub_nb.pack(fill="both", expand=True, padx=4, pady=(0, 2))

        # Sub-tab 1: Phasor Diagram
        plot_tab = ttk.Frame(sub_nb, style="Panel.TFrame")
        sub_nb.add(plot_tab, text="  Phasor Diagram  ")

        self.fig = Figure(figsize=(6.4, 4.6), dpi=100)
        self.ax_v = self.fig.add_subplot(121, projection="polar")
        self.ax_i = self.fig.add_subplot(122, projection="polar")
        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_tab)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        toolbar_frame = ttk.Frame(plot_tab, style="Panel.TFrame")
        toolbar_frame.pack(fill="x")
        self.toolbar = NavigationToolbar2Tk(self.canvas, toolbar_frame)
        self.toolbar.update()

        # Sub-tab 2: Branch Results Table
        tbl_tab = ttk.Frame(sub_nb, style="Panel.TFrame")
        sub_nb.add(tbl_tab, text="  Branch Table  ")
        self.branch_table = SummaryTable(
            tbl_tab,
            columns=[
                ("branch", "Element / Branch", 160),
                ("z", "Impedance Z", 160),
                ("v", "Voltage V", 150),
                ("i", "Current I", 150),
            ],
            height=12,
        )
        self.branch_table.pack(fill="both", expand=True, padx=6, pady=6)

        # Sub-tab 3: Step-by-Step Solution
        sol_tab = ttk.Frame(sub_nb, style="Panel.TFrame")
        sub_nb.add(sol_tab, text="  Step-by-Step Solution  ")
        self.solution = SolutionViewer(sol_tab, self._palette, title="Circuit Analysis Step-by-Step")
        self.solution.pack(fill="both", expand=True)

    def _add_labeled_entry(self, parent, row: int, label: str, var: tk.StringVar, unit_text: str = "Ω") -> ttk.Entry:
        ttk.Label(parent, text=label, style="Panel.TLabel").grid(row=row, column=0, sticky="w", pady=3)
        ent = ttk.Entry(parent, textvariable=var, width=20, font=FONT_MONO)
        ent.grid(row=row, column=1, sticky="ew", padx=5, pady=3)
        ent.bind("<Return>", lambda _e: self.compute(silent=False))
        ttk.Label(parent, text=unit_text, style="Dim.TLabel").grid(row=row, column=2, sticky="w")
        parent.columnconfigure(1, weight=1)
        return ent

    def _build_bridge_panel(self) -> None:
        f = ttk.LabelFrame(self.param_holder, text=" Unbalanced Bridge Parameters (Δ → Y) ", style="Delta.TLabelframe", padding=8)
        self._bridge_frame = f
        ttk.Label(f, text="Source Vs:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=3)
        ttk.Entry(f, textvariable=self.vs_var, width=16, font=FONT_MONO).grid(row=0, column=1, sticky="ew", padx=5, pady=3)
        ttk.Combobox(f, textvariable=self.vs_unit_var, values=get_units("voltage"), state="readonly", width=5).grid(row=0, column=2, sticky="w")

        self._add_labeled_entry(f, 1, "Z_series (Source):", self.b_zser_var)
        self._add_labeled_entry(f, 2, "Z1 (Top-Left Δ):", self.b_z1_var)
        self._add_labeled_entry(f, 3, "Z2 (Top-Right Δ):", self.b_z2_var)
        self._add_labeled_entry(f, 4, "Z5 (Bridge A-B Δ):", self.b_z5_var)
        self._add_labeled_entry(f, 5, "Z3 (Lower-Left):", self.b_z3_var)
        self._add_labeled_entry(f, 6, "Z4 (Lower-Right):", self.b_z4_var)

    def _build_sp_panel(self) -> None:
        f = ttk.LabelFrame(self.param_holder, text=" Series-Parallel + Δ/Y Subnetwork ", style="Wye.TLabelframe", padding=8)
        self._sp_frame = f
        ttk.Label(f, text="Source Vs:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=3)
        ttk.Entry(f, textvariable=self.vs_var, width=16, font=FONT_MONO).grid(row=0, column=1, sticky="ew", padx=5, pady=3)
        ttk.Combobox(f, textvariable=self.vs_unit_var, values=get_units("voltage"), state="readonly", width=5).grid(row=0, column=2, sticky="w")

        self._add_labeled_entry(f, 1, "Z_series (Feeder):", self.sp_zser_var)
        self._add_labeled_entry(f, 2, "Z_shunt (blank=none):", self.sp_zsh_var)

        ttk.Label(f, text="Subnetwork:", style="Panel.TLabel").grid(row=3, column=0, sticky="w", pady=3)
        nb = ttk.Frame(f, style="Panel.TFrame")
        nb.grid(row=3, column=1, columnspan=2, sticky="w", padx=4)
        ttk.Radiobutton(nb, text="Delta (Zab,Zbc,Zca)", variable=self.sp_net_type_var, value="delta").pack(side="left", padx=(0, 6))
        ttk.Radiobutton(nb, text="Wye (Za,Zb,Zc)", variable=self.sp_net_type_var, value="wye").pack(side="left")

        self._add_labeled_entry(f, 4, "Zab / Za :", self.sp_z1_var)
        self._add_labeled_entry(f, 5, "Zbc / Zb :", self.sp_z2_var)
        self._add_labeled_entry(f, 6, "Zca / Zc :", self.sp_z3_var)

    def _build_3ph_panel(self) -> None:
        f = ttk.LabelFrame(self.param_holder, text=" 3-Phase System Parameters (ABC) ", style="Card.TLabelframe", padding=8)
        self._tp_frame = f
        ttk.Label(f, text="Source V_LL (RMS):", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=3)
        ttk.Entry(f, textvariable=self.tp_vll_var, width=16, font=FONT_MONO).grid(row=0, column=1, sticky="ew", padx=5, pady=3)
        ttk.Combobox(f, textvariable=self.tp_vll_unit_var, values=get_units("voltage"), state="readonly", width=5).grid(row=0, column=2, sticky="w")

        self._add_labeled_entry(f, 1, "Z_line (per phase):", self.tp_zline_var)

        ttk.Label(f, text="Load Connection:", style="Panel.TLabel").grid(row=2, column=0, sticky="w", pady=3)
        cb = ttk.Frame(f, style="Panel.TFrame")
        cb.grid(row=2, column=1, columnspan=2, sticky="w", padx=4)
        ttk.Radiobutton(cb, text="Delta (Δ)", variable=self.tp_conn_var, value="delta").pack(side="left", padx=(0, 8))
        ttk.Radiobutton(cb, text="Wye (Y)", variable=self.tp_conn_var, value="wye").pack(side="left")

        ttk.Checkbutton(f, text="4-Wire Grounded Neutral (Wye only)", variable=self.tp_four_wire_var).grid(
            row=3, column=0, columnspan=3, sticky="w", pady=3
        )
        self._add_labeled_entry(f, 4, "Zab / Za :", self.tp_z1_var)
        self._add_labeled_entry(f, 5, "Zbc / Zb :", self.tp_z2_var)
        self._add_labeled_entry(f, 6, "Zca / Zc :", self.tp_z3_var)

    def _on_topo_selected(self, _event=None) -> None:
        idx = self._topo_cb.current()
        self.topology_var.set(self._topo_map.get(idx, "bridge"))
        if self.topology_var.get() == "three_phase":
            self.mode_var.set("AC")
        self._switch_topology_panel()
        self.compute(silent=True)

    def _on_mode_change(self) -> None:
        if self.topology_var.get() == "three_phase" and self.mode_var.get() == "DC":
            messagebox.showinfo("3-Phase AC Only", "Three-phase analysis requires AC mode.")
            self.mode_var.set("AC")
            return
        state = "normal" if self.mode_var.get() == "AC" else "disabled"
        self.freq_entry.configure(state=state)
        self.compute(silent=True)

    def _switch_topology_panel(self) -> None:
        for fr in (self._bridge_frame, self._sp_frame, self._tp_frame):
            fr.pack_forget()
        t = self.topology_var.get()
        if t == "bridge":
            self._bridge_frame.pack(fill="x")
        elif t == "series_parallel":
            self._sp_frame.pack(fill="x")
        else:
            self._tp_frame.pack(fill="x")

    def import_delta_wye_result(self, dw: DeltaWyeResult) -> None:
        """Populate the active topology directly from a Delta <-> Wye conversion result."""
        topo = self.topology_var.get()
        fmt = lambda z: format_rect(z, 3, pure_real_omit_j=dw.is_resistive)
        if topo == "bridge":
            self.b_z1_var.set(fmt(dw.zab_si))
            self.b_z2_var.set(fmt(dw.zca_si))
            self.b_z5_var.set(fmt(dw.zbc_si))
        elif topo == "series_parallel":
            self.sp_net_type_var.set("delta")
            self.sp_z1_var.set(fmt(dw.zab_si))
            self.sp_z2_var.set(fmt(dw.zbc_si))
            self.sp_z3_var.set(fmt(dw.zca_si))
        else:
            self.tp_conn_var.set("delta")
            self.tp_z1_var.set(fmt(dw.zab_si))
            self.tp_z2_var.set(fmt(dw.zbc_si))
            self.tp_z3_var.set(fmt(dw.zca_si))
        self.compute(silent=False)

    def _import_from_dw(self) -> None:
        if not self._get_latest_dw:
            return
        dw = self._get_latest_dw()
        if dw is None:
            messagebox.showinfo("No Δ↔Y Result", "Run a calculation in the Delta ↔ Wye tab first.")
            return
        self.import_delta_wye_result(dw)

    def compute(self, silent: bool = False) -> None:
        topo = self.topology_var.get()
        mode = self.mode_var.get()

        try:
            freq_hz = to_si(float(self.freq_var.get()), self.freq_unit_var.get(), "frequency")
            if mode == "AC" and freq_hz <= 0:
                raise ValueError("AC frequency must be strictly positive.")
            target_pf = float(self.target_pf_var.get())
            if not (0.0 < target_pf <= 1.0):
                raise ValueError("Target PF must be between 0 and 1.")

            if topo == "bridge":
                vs = to_si(parse_complex(self.vs_var.get(), "Source Vs"), self.vs_unit_var.get(), "voltage")
                res = analyze_bridge_network(
                    v_source=vs,
                    z_series=parse_complex(self.b_zser_var.get(), "Z_series"),
                    z1=parse_complex(self.b_z1_var.get(), "Z1"),
                    z2=parse_complex(self.b_z2_var.get(), "Z2"),
                    z3=parse_complex(self.b_z3_var.get(), "Z3"),
                    z4=parse_complex(self.b_z4_var.get(), "Z4"),
                    z5_bridge=parse_complex(self.b_z5_var.get(), "Z5"),
                    mode=mode,
                    frequency_hz=freq_hz,
                    target_pf=target_pf,
                )
            elif topo == "series_parallel":
                vs = to_si(parse_complex(self.vs_var.get(), "Source Vs"), self.vs_unit_var.get(), "voltage")
                sh_txt = self.sp_zsh_var.get().strip()
                z_sh = parse_complex(sh_txt, "Z_shunt") if sh_txt else None
                res = analyze_series_parallel_with_dw(
                    v_source=vs,
                    z_series=parse_complex(self.sp_zser_var.get(), "Z_series"),
                    z_shunt=z_sh,
                    net_type=self.sp_net_type_var.get(),
                    z_a_or_ab=parse_complex(self.sp_z1_var.get(), "Z1"),
                    z_b_or_bc=parse_complex(self.sp_z2_var.get(), "Z2"),
                    z_c_or_ca=parse_complex(self.sp_z3_var.get(), "Z3"),
                    mode=mode,
                    frequency_hz=freq_hz,
                    target_pf=target_pf,
                )
            else:
                v_ll = float(to_si(float(self.tp_vll_var.get()), self.tp_vll_unit_var.get(), "voltage"))
                res = analyze_three_phase_network(
                    v_ll_rms=v_ll,
                    frequency_hz=freq_hz,
                    z_line=parse_complex(self.tp_zline_var.get(), "Z_line"),
                    load_connection=self.tp_conn_var.get(),
                    z1=parse_complex(self.tp_z1_var.get(), "Z1"),
                    z2=parse_complex(self.tp_z2_var.get(), "Z2"),
                    z3=parse_complex(self.tp_z3_var.get(), "Z3"),
                    four_wire=self.tp_four_wire_var.get(),
                    target_pf=target_pf,
                )

            self.latest_result = res
            self._update_display(res)

        except Exception as exc:
            if not silent:
                messagebox.showerror("Circuit Analysis Error", str(exc))

    def _update_display(self, res: CircuitAnalysisResult) -> None:
        self.kpi_zeq.set_value(
            format_polar(res.z_eq_si, 2, "Ω"),
            format_rect(res.z_eq_si, 2, "Ω", pure_real_omit_j=(res.mode == "DC")),
        )
        self.kpi_is.set_value(
            format_polar(res.source_current_a, 3, "A"),
            f"Vs = {format_polar(res.source_voltage_v, 2, 'V')}",
        )
        p = res.power
        self.kpi_pq.set_value(
            format_eng(p.active_p_w, "W", 2),
            f"Q={format_eng(p.reactive_q_var, 'var', 2)} | S={format_eng(p.apparent_s_va, 'VA', 2)}",
        )
        pfc_txt = (
            f"PFC: {format_eng(p.c_required_f, 'F', 2)}"
            if p.c_required_f > 0
            else f"φ = {p.phase_angle_deg:.2f}°"
        )
        self.kpi_pf.set_value(f"{p.power_factor:.4f} {p.pf_type}", pfc_txt)

        self.branch_table.set_rows(res.branch_details)
        self.solution.set_text(res.steps_text)
        self._draw_phasor_diagram(res)

    def _draw_phasor_diagram(self, res: CircuitAnalysisResult) -> None:
        pal = self._palette
        self.ax_v.clear()
        self.ax_i.clear()

        v_colors = ["#38bdf8", "#fbbf24", "#4ade80", "#f472b6", "#c084fc"]
        i_colors = ["#fb923c", "#a78bfa", "#34d399", "#f87171", "#2dd4bf", "#facc15"]

        def _plot_polar_set(ax, phasors: Dict[str, complex], colors, title: str, unit: str):
            ax.set_facecolor(pal.plot_ax_bg)
            ax.set_theta_zero_location("E")
            ax.set_theta_direction(1)
            ax.tick_params(colors=pal.plot_fg, labelsize=7.5)
            ax.grid(True, color=pal.plot_grid, linestyle="--", linewidth=0.6, alpha=0.8)
            for spine in ax.spines.values():
                spine.set_color(pal.border)

            mags = [abs(z) for z in phasors.values()]
            max_mag = max(mags) if mags and max(mags) > 1e-12 else 1.0
            ax.set_ylim(0, max_mag * 1.22)

            for idx, (name, val) in enumerate(phasors.items()):
                mag, ang_deg = to_polar(val)
                ang_rad = math.radians(ang_deg)
                col = colors[idx % len(colors)]
                ax.annotate(
                    "",
                    xy=(ang_rad, mag),
                    xytext=(0, 0),
                    arrowprops=dict(arrowstyle="-|>,head_width=0.28,head_length=0.55", color=col, lw=2.2),
                )
                ax.plot([ang_rad], [mag], marker="o", markersize=3.5, color=col,
                        label=f"{name}: {mag:.2f}∠{ang_deg:.1f}° {unit}")

            ax.set_title(title, color=pal.gold if pal.name == "dark" else pal.accent, fontsize=9.5, fontweight="bold", pad=12)
            leg = ax.legend(
                loc="upper center",
                bbox_to_anchor=(0.5, -0.10),
                fontsize=7.2,
                frameon=True,
                facecolor=pal.panel,
                edgecolor=pal.border,
                ncol=1,
            )
            for txt in leg.get_texts():
                txt.set_color(pal.plot_fg)

        _plot_polar_set(self.ax_v, res.voltage_phasors, v_colors, "Voltage Phasors", "V")
        _plot_polar_set(self.ax_i, res.current_phasors, i_colors, "Current Phasors", "A")

        self.fig.patch.set_facecolor(pal.plot_bg)
        self.fig.subplots_adjust(left=0.07, right=0.95, top=0.88, bottom=0.28, wspace=0.28)
        self.canvas.draw_idle()

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._left_scroll.apply_theme(palette)
        self.solution.apply_theme(palette)
        for card in (self.kpi_zeq, self.kpi_is, self.kpi_pq, self.kpi_pf):
            card.apply_theme(palette)
        if self.latest_result is not None:
            self._draw_phasor_diagram(self.latest_result)

    def get_state(self) -> Dict[str, Any]:
        return {
            "topology": self.topology_var.get(),
            "mode": self.mode_var.get(),
            "freq": self.freq_var.get(),
            "freq_unit": self.freq_unit_var.get(),
            "vs": self.vs_var.get(),
            "vs_unit": self.vs_unit_var.get(),
            "target_pf": self.target_pf_var.get(),
            "b_zser": self.b_zser_var.get(),
            "b_z1": self.b_z1_var.get(),
            "b_z2": self.b_z2_var.get(),
            "b_z3": self.b_z3_var.get(),
            "b_z4": self.b_z4_var.get(),
            "b_z5": self.b_z5_var.get(),
            "sp_zser": self.sp_zser_var.get(),
            "sp_zsh": self.sp_zsh_var.get(),
            "sp_net_type": self.sp_net_type_var.get(),
            "sp_z1": self.sp_z1_var.get(),
            "sp_z2": self.sp_z2_var.get(),
            "sp_z3": self.sp_z3_var.get(),
            "tp_vll": self.tp_vll_var.get(),
            "tp_vll_unit": self.tp_vll_unit_var.get(),
            "tp_zline": self.tp_zline_var.get(),
            "tp_conn": self.tp_conn_var.get(),
            "tp_four_wire": self.tp_four_wire_var.get(),
            "tp_z1": self.tp_z1_var.get(),
            "tp_z2": self.tp_z2_var.get(),
            "tp_z3": self.tp_z3_var.get(),
        }

    def set_state(self, state: Dict[str, Any]) -> None:
        topo = state.get("topology", "bridge")
        self.topology_var.set(topo)
        rev = {"bridge": 0, "series_parallel": 1, "three_phase": 2}
        self._topo_cb.current(rev.get(topo, 0))
        self.mode_var.set(state.get("mode", "AC"))
        self.freq_var.set(state.get("freq", "60"))
        self.freq_unit_var.set(state.get("freq_unit", "Hz"))
        self.vs_var.set(state.get("vs", "120∠0"))
        self.vs_unit_var.set(state.get("vs_unit", "V"))
        self.target_pf_var.set(state.get("target_pf", "0.95"))
        for attr, key in [
            ("b_zser_var", "b_zser"), ("b_z1_var", "b_z1"), ("b_z2_var", "b_z2"),
            ("b_z3_var", "b_z3"), ("b_z4_var", "b_z4"), ("b_z5_var", "b_z5"),
            ("sp_zser_var", "sp_zser"), ("sp_zsh_var", "sp_zsh"), ("sp_net_type_var", "sp_net_type"),
            ("sp_z1_var", "sp_z1"), ("sp_z2_var", "sp_z2"), ("sp_z3_var", "sp_z3"),
            ("tp_vll_var", "tp_vll"), ("tp_vll_unit_var", "tp_vll_unit"), ("tp_zline_var", "tp_zline"),
            ("tp_conn_var", "tp_conn"), ("tp_z1_var", "tp_z1"), ("tp_z2_var", "tp_z2"), ("tp_z3_var", "tp_z3"),
        ]:
            if key in state:
                getattr(self, attr).set(state[key])
        self.tp_four_wire_var.set(bool(state.get("tp_four_wire", False)))
        self._switch_topology_panel()
        self.compute(silent=True)

    def get_export_data(self):
        res = self.latest_result
        if res is None:
            return "Circuit Analysis", [], "", []
        return "Circuit Analysis & Phasor Report", res.summary_rows, res.steps_text, [self.fig]
