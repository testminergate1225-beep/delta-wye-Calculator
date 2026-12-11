"""Tab 3: Electrical Transient Calculator (RL, RC, Series/Parallel RLC)."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, Dict, Optional

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure

from ..core.delta_wye import DeltaWyeResult
from ..core.transients import TransientResult, extract_rlc_from_impedance, simulate_transient
from ..core.units import auto_scale_time, format_eng, get_units, to_si
from ..utils.theme import FONT_MONO, ThemePalette, style_matplotlib_figure
from .widgets import KPICard, ScrollableFrame, SolutionViewer


class TransientsTab(ttk.Frame):
    """Time-domain RL, RC, and RLC transient analysis with Delta/Wye network import."""

    def __init__(
        self,
        parent,
        palette: ThemePalette,
        get_latest_dw: Optional[Callable[[], Optional[DeltaWyeResult]]] = None,
    ):
        super().__init__(parent, style="TFrame")
        self._palette = palette
        self._get_latest_dw = get_latest_dw
        self.latest_result: Optional[TransientResult] = None

        # Configuration vars
        self.ctype_var = tk.StringVar(value="series_rlc")
        self.exc_var = tk.StringVar(value="step")
        self.preset_var = tk.StringVar(value="Underdamped RLC Step")

        # Component vars + units
        self.r_var = tk.StringVar(value="20")
        self.r_unit_var = tk.StringVar(value="Ω")
        self.l_var = tk.StringVar(value="50")
        self.l_unit_var = tk.StringVar(value="mH")
        self.c_var = tk.StringVar(value="10")
        self.c_unit_var = tk.StringVar(value="µF")

        # Excitation & initial conditions
        self.src_var = tk.StringVar(value="100")
        self.src_unit_var = tk.StringVar(value="V")
        self.i0_var = tk.StringVar(value="0")
        self.i0_unit_var = tk.StringVar(value="A")
        self.v0_var = tk.StringVar(value="0")
        self.v0_unit_var = tk.StringVar(value="V")

        # Time window & switching parameters
        self.auto_time_var = tk.BooleanVar(value=True)
        self.tend_var = tk.StringVar(value="30")
        self.tend_unit_var = tk.StringVar(value="ms")

        self.tsw_var = tk.StringVar(value="10")
        self.tsw_unit_var = tk.StringVar(value="ms")
        self.src2_var = tk.StringVar(value="0")
        self.r2_var = tk.StringVar(value="40")

        # Delta/Wye import selector
        self.dw_branch_var = tk.StringVar(value="Za (Wye)")
        self.dw_freq_var = tk.StringVar(value="60")

        self._build_ui()
        self._update_field_states()
        self.apply_theme(palette)
        self.compute(silent=True)

    def _build_ui(self) -> None:
        paned = ttk.PanedWindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=6, pady=6)

        # ── LEFT PANE: Scrollable Parameter Controls ─────────────────────────
        left_scroll = ScrollableFrame(paned, self._palette)
        self._left_scroll = left_scroll
        paned.add(left_scroll, weight=2)
        left = left_scroll.inner

        # 1. Circuit & Excitation Selection Card
        cfg = ttk.LabelFrame(left, text=" Transient Circuit & Mode ", style="Card.TLabelframe", padding=8)
        cfg.pack(fill="x", padx=4, pady=(2, 6))

        ttk.Label(cfg, text="Preset:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=2)
        pr_cb = ttk.Combobox(
            cfg,
            textvariable=self.preset_var,
            state="readonly",
            values=[
                "Underdamped RLC Step",
                "Critically Damped RLC Step",
                "Overdamped RLC Step",
                "Series RL Energization",
                "Series RC Charging",
                "RLC Switching Surge",
                "Parallel RLC Natural Decay",
            ],
            width=26,
        )
        pr_cb.grid(row=0, column=1, columnspan=2, sticky="ew", padx=4, pady=2)
        pr_cb.bind("<<ComboboxSelected>>", self._apply_preset)

        ttk.Label(cfg, text="Circuit Type:", style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=3)
        self._ct_cb = ttk.Combobox(
            cfg,
            state="readonly",
            values=["Series RL", "Series RC", "Series RLC", "Parallel RLC"],
            width=26,
        )
        self._ct_cb.current(2)
        self._ct_cb.grid(row=1, column=1, columnspan=2, sticky="ew", padx=4, pady=3)
        self._ct_map = {0: "series_rl", 1: "series_rc", 2: "series_rlc", 3: "parallel_rlc"}
        self._ct_cb.bind("<<ComboboxSelected>>", self._on_ct_selected)

        ttk.Label(cfg, text="Excitation:", style="Panel.TLabel").grid(row=2, column=0, sticky="w", pady=3)
        exc_box = ttk.Frame(cfg, style="Panel.TFrame")
        exc_box.grid(row=2, column=1, columnspan=2, sticky="w", padx=4)
        for lbl, val in [("Step", "step"), ("Source-Free", "natural"), ("Switching", "switching")]:
            ttk.Radiobutton(
                exc_box, text=lbl, variable=self.exc_var, value=val, command=self._update_field_states
            ).pack(side="left", padx=(0, 8))
        cfg.columnconfigure(1, weight=1)

        # 2. Component Values Card
        comp = ttk.LabelFrame(left, text=" R, L, C & Initial Conditions ", style="Card.TLabelframe", padding=8)
        comp.pack(fill="x", padx=4, pady=(0, 6))

        def _row(r_idx: int, label: str, var: tk.StringVar, uvar: tk.StringVar, qty: str):
            ttk.Label(comp, text=label, style="Panel.TLabel").grid(row=r_idx, column=0, sticky="w", pady=3)
            ent = ttk.Entry(comp, textvariable=var, width=14, font=FONT_MONO)
            ent.grid(row=r_idx, column=1, sticky="ew", padx=4, pady=3)
            ent.bind("<Return>", lambda _e: self.compute(silent=False))
            cb = ttk.Combobox(comp, textvariable=uvar, values=get_units(qty), state="readonly", width=6)
            cb.grid(row=r_idx, column=2, sticky="w", pady=3)
            return ent, cb

        self.e_r, self.cb_r = _row(0, "Resistance R:", self.r_var, self.r_unit_var, "impedance")
        self.e_l, self.cb_l = _row(1, "Inductance L:", self.l_var, self.l_unit_var, "inductance")
        self.e_c, self.cb_c = _row(2, "Capacitance C:", self.c_var, self.c_unit_var, "capacitance")

        self.lbl_src = ttk.Label(comp, text="Source Vs:", style="Panel.TLabel")
        self.lbl_src.grid(row=3, column=0, sticky="w", pady=3)
        self.e_src = ttk.Entry(comp, textvariable=self.src_var, width=14, font=FONT_MONO)
        self.e_src.grid(row=3, column=1, sticky="ew", padx=4, pady=3)
        self.cb_src = ttk.Combobox(comp, textvariable=self.src_unit_var, values=get_units("voltage"), state="readonly", width=6)
        self.cb_src.grid(row=3, column=2, sticky="w", pady=3)

        self.e_i0, self.cb_i0 = _row(4, "Initial i_L(0⁻):", self.i0_var, self.i0_unit_var, "current")
        self.e_v0, self.cb_v0 = _row(5, "Initial v_C(0⁻):", self.v0_var, self.v0_unit_var, "voltage")

        ttk.Checkbutton(
            comp, text="Auto-scale simulation window", variable=self.auto_time_var, command=self._update_field_states
        ).grid(row=6, column=0, columnspan=3, sticky="w", pady=(6, 2))
        self.e_tend, self.cb_tend = _row(7, "End Time t_end:", self.tend_var, self.tend_unit_var, "time")
        comp.columnconfigure(1, weight=1)

        # 3. Switching Event Card (Stage 2)
        self.sw_card = ttk.LabelFrame(left, text=" Switching Event (at t = t_sw) ", style="Delta.TLabelframe", padding=8)
        self.sw_card.pack(fill="x", padx=4, pady=(0, 6))

        ttk.Label(self.sw_card, text="Switch Time t_sw:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=2)
        self.e_tsw = ttk.Entry(self.sw_card, textvariable=self.tsw_var, width=14, font=FONT_MONO)
        self.e_tsw.grid(row=0, column=1, sticky="ew", padx=4, pady=2)
        self.cb_tsw = ttk.Combobox(self.sw_card, textvariable=self.tsw_unit_var, values=get_units("time"), state="readonly", width=6)
        self.cb_tsw.grid(row=0, column=2, sticky="w", pady=2)

        ttk.Label(self.sw_card, text="Post-Switch Source:", style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        self.e_src2 = ttk.Entry(self.sw_card, textvariable=self.src2_var, width=14, font=FONT_MONO)
        self.e_src2.grid(row=1, column=1, sticky="ew", padx=4, pady=2)
        ttk.Label(self.sw_card, text="(same unit)", style="Dim.TLabel").grid(row=1, column=2, sticky="w")

        ttk.Label(self.sw_card, text="Post-Switch R₂:", style="Panel.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        self.e_r2 = ttk.Entry(self.sw_card, textvariable=self.r2_var, width=14, font=FONT_MONO)
        self.e_r2.grid(row=2, column=1, sticky="ew", padx=4, pady=2)
        ttk.Label(self.sw_card, text="(same unit)", style="Dim.TLabel").grid(row=2, column=2, sticky="w")
        self.sw_card.columnconfigure(1, weight=1)

        # 4. Import from Delta/Wye Card
        imp = ttk.LabelFrame(left, text=" Import From Delta ↔ Wye Network ", style="Wye.TLabelframe", padding=8)
        imp.pack(fill="x", padx=4, pady=(0, 6))

        ttk.Label(imp, text="Branch:", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=2)
        ttk.Combobox(
            imp,
            textvariable=self.dw_branch_var,
            state="readonly",
            values=["Za (Wye)", "Zb (Wye)", "Zc (Wye)", "Zab (Delta)", "Zbc (Delta)", "Zca (Delta)"],
            width=14,
        ).grid(row=0, column=1, sticky="ew", padx=4, pady=2)
        ttk.Label(imp, text="at f (Hz):", style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(imp, textvariable=self.dw_freq_var, width=12, font=FONT_MONO).grid(row=1, column=1, sticky="ew", padx=4, pady=2)
        ttk.Button(imp, text="Extract R, L/C from Δ↔Y", command=self._import_from_dw).grid(
            row=2, column=0, columnspan=2, sticky="ew", pady=(6, 2)
        )
        imp.columnconfigure(1, weight=1)

        # Simulate Button
        ttk.Button(
            left,
            text="Simulate Transient Response",
            style="Accent.TButton",
            command=lambda: self.compute(silent=False),
        ).pack(fill="x", padx=4, pady=6)

        # ── RIGHT PANE: KPIs + Plots + Solution ──────────────────────────────
        right = ttk.Frame(paned, style="TFrame")
        paned.add(right, weight=3)

        kpi_row = ttk.Frame(right, style="TFrame")
        kpi_row.pack(fill="x", padx=4, pady=(2, 6))
        self.kpi_regime = KPICard(kpi_row, "DAMPING REGIME", "—", "", "accent", self._palette)
        self.kpi_const = KPICard(kpi_row, "TIME CONST / ζ", "—", "", "wye", self._palette)
        self.kpi_peak = KPICard(kpi_row, "PEAK & OVERSHOOT", "—", "", "delta", self._palette)
        self.kpi_settle = KPICard(kpi_row, "2% SETTLING TIME", "—", "", "ok", self._palette)
        for card in (self.kpi_regime, self.kpi_const, self.kpi_peak, self.kpi_settle):
            card.pack(side="left", fill="x", expand=True, padx=3)

        sub_nb = ttk.Notebook(right)
        sub_nb.pack(fill="both", expand=True, padx=4, pady=(0, 2))

        plot_tab = ttk.Frame(sub_nb, style="Panel.TFrame")
        sub_nb.add(plot_tab, text="  Time-Domain Waveforms  ")

        self.fig = Figure(figsize=(6.8, 4.9), dpi=100)
        self.ax_v = self.fig.add_subplot(211)
        self.ax_i = self.fig.add_subplot(212, sharex=self.ax_v)
        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_tab)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        tb_frame = ttk.Frame(plot_tab, style="Panel.TFrame")
        tb_frame.pack(fill="x")
        self.toolbar = NavigationToolbar2Tk(self.canvas, tb_frame)
        self.toolbar.update()

        sol_tab = ttk.Frame(sub_nb, style="Panel.TFrame")
        sub_nb.add(sol_tab, text="  Analytical Equations & Steps  ")
        self.solution = SolutionViewer(sol_tab, self._palette, title="Transient Analysis Solution")
        self.solution.pack(fill="both", expand=True)

    def _on_ct_selected(self, _event=None) -> None:
        self.ctype_var.set(self._ct_map.get(self._ct_cb.current(), "series_rlc"))
        self._update_field_states()
        self.compute(silent=True)

    def _update_field_states(self) -> None:
        ct = self.ctype_var.get()
        exc = self.exc_var.get()

        use_l = ct in ("series_rl", "series_rlc", "parallel_rlc")
        use_c = ct in ("series_rc", "series_rlc", "parallel_rlc")

        self.e_l.configure(state="normal" if use_l else "disabled")
        self.e_i0.configure(state="normal" if use_l else "disabled")
        self.e_c.configure(state="normal" if use_c else "disabled")
        self.e_v0.configure(state="normal" if use_c else "disabled")

        if ct == "parallel_rlc":
            self.lbl_src.configure(text="Current Source Is:")
            self.cb_src.configure(values=get_units("current"))
            if self.src_unit_var.get() not in get_units("current"):
                self.src_unit_var.set("A")
        else:
            self.lbl_src.configure(text="Voltage Source Vs:")
            self.cb_src.configure(values=get_units("voltage"))
            if self.src_unit_var.get() not in get_units("voltage"):
                self.src_unit_var.set("V")

        self.e_src.configure(state="disabled" if exc == "natural" else "normal")
        self.e_tend.configure(state="disabled" if self.auto_time_var.get() else "normal")

        sw_state = "normal" if exc == "switching" else "disabled"
        for w in (self.e_tsw, self.e_src2, self.e_r2):
            w.configure(state=sw_state)

    def _apply_preset(self, _event=None) -> None:
        p = self.preset_var.get()
        self.auto_time_var.set(True)
        if p == "Underdamped RLC Step":
            self._ct_cb.current(2); self.ctype_var.set("series_rlc"); self.exc_var.set("step")
            self.r_var.set("20"); self.r_unit_var.set("Ω")
            self.l_var.set("50"); self.l_unit_var.set("mH")
            self.c_var.set("10"); self.c_unit_var.set("µF")
            self.src_var.set("100"); self.src_unit_var.set("V"); self.i0_var.set("0"); self.v0_var.set("0")
        elif p == "Critically Damped RLC Step":
            self._ct_cb.current(2); self.ctype_var.set("series_rlc"); self.exc_var.set("step")
            self.r_var.set("141.4214"); self.r_unit_var.set("Ω")
            self.l_var.set("50"); self.l_unit_var.set("mH")
            self.c_var.set("10"); self.c_unit_var.set("µF")
            self.src_var.set("100"); self.src_unit_var.set("V"); self.i0_var.set("0"); self.v0_var.set("0")
        elif p == "Overdamped RLC Step":
            self._ct_cb.current(2); self.ctype_var.set("series_rlc"); self.exc_var.set("step")
            self.r_var.set("300"); self.r_unit_var.set("Ω")
            self.l_var.set("50"); self.l_unit_var.set("mH")
            self.c_var.set("10"); self.c_unit_var.set("µF")
            self.src_var.set("100"); self.src_unit_var.set("V"); self.i0_var.set("0"); self.v0_var.set("0")
        elif p == "Series RL Energization":
            self._ct_cb.current(0); self.ctype_var.set("series_rl"); self.exc_var.set("step")
            self.r_var.set("10"); self.r_unit_var.set("Ω")
            self.l_var.set("100"); self.l_unit_var.set("mH")
            self.src_var.set("120"); self.src_unit_var.set("V"); self.i0_var.set("0")
        elif p == "Series RC Charging":
            self._ct_cb.current(1); self.ctype_var.set("series_rc"); self.exc_var.set("step")
            self.r_var.set("1"); self.r_unit_var.set("kΩ")
            self.c_var.set("47"); self.c_unit_var.set("µF")
            self.src_var.set("24"); self.src_unit_var.set("V"); self.v0_var.set("0")
        elif p == "RLC Switching Surge":
            self._ct_cb.current(2); self.ctype_var.set("series_rlc"); self.exc_var.set("switching")
            self.r_var.set("15"); self.r_unit_var.set("Ω")
            self.l_var.set("40"); self.l_unit_var.set("mH")
            self.c_var.set("15"); self.c_unit_var.set("µF")
            self.src_var.set("200"); self.src_unit_var.set("V"); self.i0_var.set("0"); self.v0_var.set("0")
            self.auto_time_var.set(False); self.tend_var.set("45"); self.tend_unit_var.set("ms")
            self.tsw_var.set("18"); self.tsw_unit_var.set("ms")
            self.src2_var.set("0"); self.r2_var.set("60")
        elif p == "Parallel RLC Natural Decay":
            self._ct_cb.current(3); self.ctype_var.set("parallel_rlc"); self.exc_var.set("natural")
            self.r_var.set("100"); self.r_unit_var.set("Ω")
            self.l_var.set("25"); self.l_unit_var.set("mH")
            self.c_var.set("10"); self.c_unit_var.set("µF")
            self.src_unit_var.set("A"); self.v0_var.set("50"); self.i0_var.set("0.5")
        self._update_field_states()
        self.compute(silent=True)

    def import_delta_wye_result(self, dw: DeltaWyeResult) -> None:
        """Extract R and L or C from a selected branch of the Delta <-> Wye result."""
        branch_map = {
            "Za (Wye)": dw.za_si,
            "Zb (Wye)": dw.zb_si,
            "Zc (Wye)": dw.zc_si,
            "Zab (Delta)": dw.zab_si,
            "Zbc (Delta)": dw.zbc_si,
            "Zca (Delta)": dw.zca_si,
        }
        z_si = branch_map.get(self.dw_branch_var.get(), dw.za_si)
        try:
            freq = float(self.dw_freq_var.get())
            r_val, l_val, c_val, suggested = extract_rlc_from_impedance(z_si, freq)
        except Exception as exc:
            messagebox.showerror("Import Error", str(exc))
            return

        self.r_var.set(f"{max(r_val, 0.1):.4g}")
        self.r_unit_var.set("Ω")
        if l_val is not None:
            self.l_var.set(f"{l_val * 1e3:.4g}")
            self.l_unit_var.set("mH")
            self._ct_cb.current(0)
            self.ctype_var.set("series_rl")
        elif c_val is not None:
            self.c_var.set(f"{c_val * 1e6:.4g}")
            self.c_unit_var.set("µF")
            self._ct_cb.current(1)
            self.ctype_var.set("series_rc")
        else:
            # Pure resistive -> keep current L or C in RL mode
            self._ct_cb.current(0)
            self.ctype_var.set("series_rl")

        self.auto_time_var.set(True)
        self._update_field_states()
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
        ct = self.ctype_var.get()
        exc = self.exc_var.get()
        try:
            r_si = float(to_si(float(self.r_var.get()), self.r_unit_var.get(), "impedance"))
            l_si = float(to_si(float(self.l_var.get()), self.l_unit_var.get(), "inductance")) if ct != "series_rc" else 0.0
            c_si = float(to_si(float(self.c_var.get()), self.c_unit_var.get(), "capacitance")) if ct != "series_rl" else 0.0

            src_qty = "current" if ct == "parallel_rlc" else "voltage"
            src_si = float(to_si(float(self.src_var.get()), self.src_unit_var.get(), src_qty)) if exc != "natural" else 0.0
            i0_si = float(to_si(float(self.i0_var.get()), self.i0_unit_var.get(), "current")) if ct != "series_rc" else 0.0
            v0_si = float(to_si(float(self.v0_var.get()), self.v0_unit_var.get(), "voltage")) if ct != "series_rl" else 0.0

            tend_si = None if self.auto_time_var.get() else float(to_si(float(self.tend_var.get()), self.tend_unit_var.get(), "time"))
            tsw_si = float(to_si(float(self.tsw_var.get()), self.tsw_unit_var.get(), "time")) if exc == "switching" else None
            src2_si = float(to_si(float(self.src2_var.get()), self.src_unit_var.get(), src_qty)) if exc == "switching" else None
            r2_si = float(to_si(float(self.r2_var.get()), self.r_unit_var.get(), "impedance")) if exc == "switching" else None

            res = simulate_transient(
                circuit_type=ct,
                excitation=exc,
                r_ohm=r_si,
                l_henry=l_si,
                c_farad=c_si,
                source_val=src_si,
                i0=i0_si,
                v0=v0_si,
                t_end_s=tend_si,
                t_switch_s=tsw_si,
                source_val_2=src2_si,
                r_ohm_2=r2_si,
            )
            self.latest_result = res
            self._update_display(res)

        except Exception as exc_err:
            if not silent:
                messagebox.showerror("Transient Calculation Error", str(exc_err))

    def _update_display(self, res: TransientResult) -> None:
        self.kpi_regime.set_value(res.damping_regime, res.roots_str)
        if res.zeta is not None:
            self.kpi_const.set_value(f"ζ = {res.zeta:.4f}", f"ω₀ = {res.omega_0:.3g} rad/s")
        elif res.tau_s is not None:
            self.kpi_const.set_value(f"τ = {format_eng(res.tau_s, 's', 3)}", "First-order decay")
        else:
            self.kpi_const.set_value("—", "")

        unit_pk = "A" if res.circuit_type in ("series_rl", "parallel_rlc") else "V"
        self.kpi_peak.set_value(
            format_eng(res.peak_val, unit_pk, 3),
            f"OS: {res.overshoot_pct:.1f}% @ {format_eng(res.peak_time_s, 's', 2)}",
        )
        self.kpi_settle.set_value(
            format_eng(res.settling_time_s, "s", 3) if res.settling_time_s else "∞ (Undamped)",
            "Within ±2% steady state",
        )

        self.solution.set_text(res.steps_text)
        self._draw_plots(res)

    def _draw_plots(self, res: TransientResult) -> None:
        pal = self._palette
        self.ax_v.clear()
        self.ax_i.clear()

        t_scale, t_unit = auto_scale_time(float(res.t[-1]))
        t_plot = res.t * t_scale

        # Top plot: Voltages
        self.ax_v.plot(t_plot, res.primary_v, color="#38bdf8", lw=2.2, label=res.primary_v_label)
        if res.secondary_v is not None:
            self.ax_v.plot(t_plot, res.secondary_v, color="#fb923c", lw=1.7, ls="--", label=res.secondary_v_label)
        if res.tertiary_v is not None:
            self.ax_v.plot(t_plot, res.tertiary_v, color="#4ade80", lw=1.4, ls=":", label=res.tertiary_v_label)

        # Bottom plot: Currents
        self.ax_i.plot(t_plot, res.current, color="#c084fc", lw=2.2, label=res.current_label)
        extra_cols = ["#4ade80", "#fbbf24"]
        for idx, (lbl, arr) in enumerate(res.extra_currents.items()):
            self.ax_i.plot(t_plot, arr, color=extra_cols[idx % len(extra_cols)], lw=1.5, ls="--", label=lbl)

        # Markers for time constant / switching event
        for ax in (self.ax_v, self.ax_i):
            if res.t_switch_s is not None:
                ax.axvline(res.t_switch_s * t_scale, color="#f87171", ls="-.", lw=1.4, label=f"Switch t_sw ({res.t_switch_s*t_scale:.2f} {t_unit})")
            elif res.tau_s is not None and res.tau_s * t_scale < t_plot[-1]:
                ax.axvline(res.tau_s * t_scale, color="#fbbf24", ls=":", lw=1.2, alpha=0.85, label=f"τ ({res.tau_s*t_scale:.2f} {t_unit})")

        self.ax_v.set_title(f"Transient Voltage Response — {res.damping_regime}", fontsize=9.5, fontweight="bold")
        self.ax_v.set_ylabel("Voltage [V]", fontsize=8.5)
        self.ax_i.set_title("Transient Current Response", fontsize=9.5, fontweight="bold")
        self.ax_i.set_ylabel("Current [A]", fontsize=8.5)
        self.ax_i.set_xlabel(f"Time t [{t_unit}]", fontsize=8.5)

        style_matplotlib_figure(self.fig, [self.ax_v, self.ax_i], pal)
        for ax in (self.ax_v, self.ax_i):
            leg = ax.legend(loc="best", fontsize=7.5, frameon=True, facecolor=pal.panel, edgecolor=pal.border)
            for txt in leg.get_texts():
                txt.set_color(pal.plot_fg)

        self.fig.tight_layout(pad=1.5)
        self.canvas.draw_idle()

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self._left_scroll.apply_theme(palette)
        self.solution.apply_theme(palette)
        for card in (self.kpi_regime, self.kpi_const, self.kpi_peak, self.kpi_settle):
            card.apply_theme(palette)
        if self.latest_result is not None:
            self._draw_plots(self.latest_result)

    def get_state(self) -> Dict[str, Any]:
        return {
            "ctype": self.ctype_var.get(),
            "exc": self.exc_var.get(),
            "r": self.r_var.get(), "r_unit": self.r_unit_var.get(),
            "l": self.l_var.get(), "l_unit": self.l_unit_var.get(),
            "c": self.c_var.get(), "c_unit": self.c_unit_var.get(),
            "src": self.src_var.get(), "src_unit": self.src_unit_var.get(),
            "i0": self.i0_var.get(), "i0_unit": self.i0_unit_var.get(),
            "v0": self.v0_var.get(), "v0_unit": self.v0_unit_var.get(),
            "auto_time": self.auto_time_var.get(),
            "tend": self.tend_var.get(), "tend_unit": self.tend_unit_var.get(),
            "tsw": self.tsw_var.get(), "tsw_unit": self.tsw_unit_var.get(),
            "src2": self.src2_var.get(), "r2": self.r2_var.get(),
        }

    def set_state(self, state: Dict[str, Any]) -> None:
        ct = state.get("ctype", "series_rlc")
        self.ctype_var.set(ct)
        rev = {"series_rl": 0, "series_rc": 1, "series_rlc": 2, "parallel_rlc": 3}
        self._ct_cb.current(rev.get(ct, 2))
        self.exc_var.set(state.get("exc", "step"))
        for attr, key in [
            ("r_var", "r"), ("r_unit_var", "r_unit"), ("l_var", "l"), ("l_unit_var", "l_unit"),
            ("c_var", "c"), ("c_unit_var", "c_unit"), ("src_var", "src"), ("src_unit_var", "src_unit"),
            ("i0_var", "i0"), ("i0_unit_var", "i0_unit"), ("v0_var", "v0"), ("v0_unit_var", "v0_unit"),
            ("tend_var", "tend"), ("tend_unit_var", "tend_unit"), ("tsw_var", "tsw"), ("tsw_unit_var", "tsw_unit"),
            ("src2_var", "src2"), ("r2_var", "r2"),
        ]:
            if key in state:
                getattr(self, attr).set(state[key])
        self.auto_time_var.set(bool(state.get("auto_time", True)))
        self._update_field_states()
        self.compute(silent=True)

    def get_export_data(self):
        res = self.latest_result
        if res is None:
            return "Transient Analysis", [], "", []
        return "Electrical Transient Analysis Report", res.summary_rows, res.steps_text, [self.fig]
