"""Main Desktop Application Window for the DELTA <-> WYE & EE Calculator Suite."""

from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from .. import __app_name__, __author__, __version__
from ..core.delta_wye import DeltaWyeResult
from ..utils.exporter import export_csv_report, export_pdf_report
from ..utils.session import load_session, save_session
from ..utils.theme import THEMES, ThemePalette, apply_ttk_theme
from .tab_circuit import CircuitAnalysisTab
from .tab_complex_calc import ComplexCalcTab
from .tab_delta_wye import DeltaWyeTab
from .tab_transients import TransientsTab
from .tab_transmission import TransmissionLineTab


def resource_path(relative_path: str) -> str:
    """Resolve bundled asset path cleanly in both development and PyInstaller one-file EXE."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    return os.path.join(base, relative_path)


class EESuiteApplication:
    """Top-level Tkinter desktop application coordinating all five EE modules."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.theme_name = "dark"
        self.palette: ThemePalette = THEMES[self.theme_name]
        self._latest_dw: Optional[DeltaWyeResult] = None
        self._current_session_path: Optional[str] = None

        self.root.title(f"{__app_name__}  v{__version__}")
        self._configure_window_geometry()
        self._set_icon()

        apply_ttk_theme(self.root, self.palette)
        self._build_menu()
        self._build_header()
        self._build_tabs()
        self._build_statusbar()
        self._apply_theme_everywhere()

    def _configure_window_geometry(self) -> None:
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        w = min(max(1180, int(sw * 0.86)), 1560)
        h = min(max(720, int(sh * 0.86)), 980)
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2 - 20)
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.minsize(1020, 640)

    def _set_icon(self) -> None:
        ico_path = resource_path("IIEE2.ico")
        if os.path.isfile(ico_path):
            try:
                self.root.iconbitmap(ico_path)
            except Exception:
                pass

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Save Session (.dwproj)...", accelerator="Ctrl+S", command=self.save_session_dialog)
        file_menu.add_command(label="Load Session (.dwproj)...", accelerator="Ctrl+O", command=self.load_session_dialog)
        file_menu.add_separator()
        file_menu.add_command(label="Export Active Tab to PDF...", command=self.export_active_pdf)
        file_menu.add_command(label="Export All Modules to CSV...", command=self.export_all_csv)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)
        menubar.add_cascade(label="File", menu=file_menu)

        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Toggle Dark / Light Theme", accelerator="Ctrl+T", command=self.toggle_theme)
        menubar.add_cascade(label="View", menu=view_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Input Format Guide", command=self._show_format_guide)
        help_menu.add_command(label="About", command=self._show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

        self.root.config(menu=menubar)
        self.root.bind_all("<Control-s>", lambda _e: self.save_session_dialog())
        self.root.bind_all("<Control-o>", lambda _e: self.load_session_dialog())
        self.root.bind_all("<Control-t>", lambda _e: self.toggle_theme())

    def _build_header(self) -> None:
        hdr = ttk.Frame(self.root, style="Subpanel.TFrame", padding=(12, 8))
        hdr.pack(fill="x")
        self._header_frame = hdr

        left = ttk.Frame(hdr, style="Subpanel.TFrame")
        left.pack(side="left", fill="x", expand=True)
        ttk.Label(left, text="⚡  DELTA ↔ WYE & ELECTRICAL ENGINEERING SUITE", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            left,
            text="Star-Delta Converter  •  AC/DC Circuit & Phasor Analysis  •  RL/RC/RLC Transients  •  Transmission Line Simulator",
            style="SubTitle.TLabel",
        ).pack(anchor="w")

        right = ttk.Frame(hdr, style="Subpanel.TFrame")
        right.pack(side="right")

        ttk.Button(right, text="💾 Save Session", command=self.save_session_dialog).pack(side="left", padx=3)
        ttk.Button(right, text="📂 Load Session", command=self.load_session_dialog).pack(side="left", padx=3)
        ttk.Button(right, text="📄 Export PDF", command=self.export_active_pdf).pack(side="left", padx=3)
        ttk.Button(right, text="📊 Export CSV", command=self.export_all_csv).pack(side="left", padx=3)
        self.theme_btn = ttk.Button(right, text="☀ Light Theme", style="Accent.TButton", command=self.toggle_theme)
        self.theme_btn.pack(side="left", padx=(6, 0))

    def _build_tabs(self) -> None:
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=6, pady=(4, 2))

        self.tab_dw = DeltaWyeTab(
            self.notebook,
            self.palette,
            on_result_updated=self._on_dw_updated,
            on_send_to_circuit=self._send_dw_to_circuit,
            on_send_to_transient=self._send_dw_to_transient,
            on_send_to_txline=self._send_dw_to_txline,
        )
        self.tab_circuit = CircuitAnalysisTab(
            self.notebook,
            self.palette,
            get_latest_dw=lambda: self._latest_dw,
        )
        self.tab_transients = TransientsTab(
            self.notebook,
            self.palette,
            get_latest_dw=lambda: self._latest_dw,
        )
        self.tab_txline = TransmissionLineTab(
            self.notebook,
            self.palette,
            get_latest_dw=lambda: self._latest_dw,
        )
        self.tab_complex = ComplexCalcTab(self.notebook, self.palette)

        self.tabs = [
            self.tab_dw,
            self.tab_circuit,
            self.tab_transients,
            self.tab_txline,
            self.tab_complex,
        ]

        self.notebook.add(self.tab_dw, text="  1. Delta ↔ Wye Converter  ")
        self.notebook.add(self.tab_circuit, text="  2. Circuit Analysis & Phasors  ")
        self.notebook.add(self.tab_transients, text="  3. Transient Calculator (RL/RC/RLC)  ")
        self.notebook.add(self.tab_txline, text="  4. Transmission Line Simulator  ")
        self.notebook.add(self.tab_complex, text="  5. Polar ↔ Rect & Complex Calc  ")

    def _build_statusbar(self) -> None:
        bar = ttk.Frame(self.root, style="Subpanel.TFrame", padding=(10, 4))
        bar.pack(fill="x", side="bottom")
        self.status_var = tk.StringVar(
            value=f"Ready  |  v{__version__} by {__author__}  |  Ctrl+S Save • Ctrl+O Load • Ctrl+T Theme"
        )
        ttk.Label(bar, textvariable=self.status_var, style="SubTitle.TLabel").pack(side="left")

    def _set_status(self, msg: str) -> None:
        self.status_var.set(msg)

    # ── Cross-Tab Integration Callbacks ──────────────────────────────────────
    def _on_dw_updated(self, res: DeltaWyeResult) -> None:
        self._latest_dw = res

    def _send_dw_to_circuit(self, res: DeltaWyeResult) -> None:
        self.notebook.select(self.tab_circuit)
        self.tab_circuit.import_delta_wye_result(res)
        self._set_status("Imported Delta ↔ Wye impedances into Circuit Analysis.")

    def _send_dw_to_transient(self, res: DeltaWyeResult) -> None:
        self.notebook.select(self.tab_transients)
        self.tab_transients.import_delta_wye_result(res)
        self._set_status("Extracted R, L/C from Delta ↔ Wye network into Transient Calculator.")

    def _send_dw_to_txline(self, res: DeltaWyeResult) -> None:
        self.notebook.select(self.tab_txline)
        self.tab_txline.import_delta_wye_result(res, side="recv")
        self._set_status("Inserted Delta ↔ Wye impedance at Transmission Line Receiving End.")

    # ── Theme Switching ──────────────────────────────────────────────────────
    def toggle_theme(self) -> None:
        self.theme_name = "light" if self.theme_name == "dark" else "dark"
        self.palette = THEMES[self.theme_name]
        self._apply_theme_everywhere()
        self._set_status(f"Switched to {self.theme_name.title()} theme.")

    def _apply_theme_everywhere(self) -> None:
        apply_ttk_theme(self.root, self.palette)
        self.theme_btn.configure(
            text="☀ Light Theme" if self.theme_name == "dark" else "🌙 Dark Theme"
        )
        for tab in self.tabs:
            tab.apply_theme(self.palette)

    # ── Session Save / Load ──────────────────────────────────────────────────
    def save_session_dialog(self) -> None:
        path = filedialog.asksaveasfilename(
            defaultextension=".dwproj",
            filetypes=[("EE Suite Project", "*.dwproj"), ("JSON File", "*.json"), ("All Files", "*.*")],
            title="Save Calculation Session",
        )
        if not path:
            return
        try:
            state = {
                "theme": self.theme_name,
                "active_tab": self.notebook.index(self.notebook.select()),
                "delta_wye": self.tab_dw.get_state(),
                "circuit": self.tab_circuit.get_state(),
                "transients": self.tab_transients.get_state(),
                "transmission": self.tab_txline.get_state(),
                "complex_calc": self.tab_complex.get_state(),
            }
            save_session(path, state)
            self._current_session_path = path
            self._set_status(f"Session saved: {os.path.basename(path)}")
            messagebox.showinfo("Session Saved", f"Workspace saved successfully to:\n{path}")
        except Exception as exc:
            messagebox.showerror("Save Session Error", str(exc))

    def load_session_dialog(self) -> None:
        path = filedialog.askopenfilename(
            filetypes=[("EE Suite Project", "*.dwproj"), ("JSON File", "*.json"), ("All Files", "*.*")],
            title="Load Calculation Session",
        )
        if not path:
            return
        try:
            state = load_session(path)
            if "delta_wye" in state:
                self.tab_dw.set_state(state["delta_wye"])
            if "circuit" in state:
                self.tab_circuit.set_state(state["circuit"])
            if "transients" in state:
                self.tab_transients.set_state(state["transients"])
            if "transmission" in state:
                self.tab_txline.set_state(state["transmission"])
            if "complex_calc" in state:
                self.tab_complex.set_state(state["complex_calc"])
            if state.get("theme") in THEMES and state["theme"] != self.theme_name:
                self.theme_name = state["theme"]
                self.palette = THEMES[self.theme_name]
                self._apply_theme_everywhere()
            if "active_tab" in state:
                idx = int(state["active_tab"])
                if 0 <= idx < len(self.tabs):
                    self.notebook.select(idx)
            self._current_session_path = path
            self._set_status(f"Loaded session: {os.path.basename(path)}")
        except Exception as exc:
            messagebox.showerror("Load Session Error", str(exc))

    # ── Export CSV & PDF ─────────────────────────────────────────────────────
    def export_active_pdf(self) -> None:
        idx = self.notebook.index(self.notebook.select())
        tab = self.tabs[idx]
        title, rows, steps, figs = tab.get_export_data()
        if not rows and not steps:
            messagebox.showinfo("Nothing to Export", "Run a calculation in the active tab first.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF Engineering Report", "*.pdf")],
            title=f"Export {title} as PDF",
        )
        if not path:
            return
        try:
            export_pdf_report(path, title, rows, steps, figures=figs)
            self._set_status(f"Exported PDF report: {os.path.basename(path)}")
            messagebox.showinfo("PDF Exported", f"PDF engineering report saved to:\n{path}")
        except Exception as exc:
            messagebox.showerror("PDF Export Error", str(exc))

    def export_all_csv(self) -> None:
        sections = []
        for tab in self.tabs:
            title, rows, _steps, _figs = tab.get_export_data()
            if rows:
                sections.append((title, rows))
        if not sections:
            messagebox.showinfo("Nothing to Export", "No calculated results available to export.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV Spreadsheet", "*.csv")],
            title="Export All Results to CSV",
        )
        if not path:
            return
        try:
            export_csv_report(path, sections)
            self._set_status(f"Exported CSV summary: {os.path.basename(path)}")
            messagebox.showinfo("CSV Exported", f"Summary spreadsheet saved to:\n{path}")
        except Exception as exc:
            messagebox.showerror("CSV Export Error", str(exc))

    # ── Help Dialogs ─────────────────────────────────────────────────────────
    def _show_format_guide(self) -> None:
        messagebox.showinfo(
            "Impedance & Complex Input Format Guide",
            "All impedance and phasor fields accept any of these formats:\n\n"
            "  • Pure Resistive / Real :  30,  4.75,  1.2e3\n"
            "  • Pure Reactive / Imag  :  j15,  -j20.5,  8j\n"
            "  • Rectangular (R ± jX)  :  12 + j9,  18-j6,  3+4j\n"
            "  • Polar (r ∠ θ degrees) :  25∠36.87,  120<0,  10@-45°\n\n"
            "Tips:\n"
            "  • Use 'Send To' buttons on Tab 1 to feed Delta/Wye networks directly\n"
            "    into Circuit Analysis, Transient Calculator, or Transmission Line.\n"
            "  • Save/Load complete projects with Ctrl+S / Ctrl+O.\n"
            "  • Export formatted reports with embedded plots to PDF or CSV.",
        )

    def _show_about(self) -> None:
        messagebox.showinfo(
            f"About {__app_name__}",
            f"{__app_name__}\n"
            f"Version {__version__}  —  by {__author__}\n\n"
            "Modules included:\n"
            "  1. Enhanced Delta ↔ Wye Converter (Live Schematic, Balanced/Unbalanced)\n"
            "  2. AC/DC Circuit Analysis, Phasor Diagrams & Power Factor Correction\n"
            "  3. Electrical Transient Calculator (RL, RC, Series/Parallel RLC)\n"
            "  4. Transmission Line Simulator (Short, Nominal-π/T, Distributed, ABCD, SIL)\n"
            "  5. Polar ↔ Rectangular & Mixed-Mode Complex Calculator\n\n"
            "Built with Python 3, Tkinter/ttk, NumPy, and Matplotlib.",
        )


def launch_app() -> None:
    """Enable Windows DPI awareness (when available) and start the Tkinter mainloop."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass

    root = tk.Tk()
    EESuiteApplication(root)
    root.mainloop()
