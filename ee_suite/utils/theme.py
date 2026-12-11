"""Dark and Light theme palettes, ttk styling, and Matplotlib figure theming."""

from __future__ import annotations

from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk
from typing import Dict


@dataclass(frozen=True)
class ThemePalette:
    name: str
    bg: str              # Root window background
    panel: str           # Card / panel background
    subpanel: str        # Nested panel / header strip
    input_bg: str        # Editable Entry / Combobox bg
    result_bg: str       # Read-only result / console bg
    border: str          # Hairline borders & separators
    fg: str              # Primary text
    fg_dim: str          # Secondary / muted labels
    accent: str          # Primary accent (blue/cyan)
    accent_hover: str
    delta: str           # Delta network accent (orange)
    wye: str             # Wye network accent (purple/violet)
    gold: str            # Title / highlight gold
    ok: str              # Positive / pass green
    warn: str            # Warning amber
    err: str             # Error red
    btn_bg: str
    btn_fg: str
    btn_active: str
    plot_bg: str
    plot_ax_bg: str
    plot_grid: str
    plot_fg: str


DARK_THEME = ThemePalette(
    name="dark",
    bg="#111625",
    panel="#1a2138",
    subpanel="#151b2e",
    input_bg="#232c47",
    result_bg="#0d111d",
    border="#2e3a5c",
    fg="#e8edf7",
    fg_dim="#95a3c4",
    accent="#38bdf8",
    accent_hover="#0ea5e9",
    delta="#fb923c",
    wye="#c084fc",
    gold="#fbbf24",
    ok="#4ade80",
    warn="#f59e0b",
    err="#f87171",
    btn_bg="#243052",
    btn_fg="#f1f5f9",
    btn_active="#334575",
    plot_bg="#141a2c",
    plot_ax_bg="#0f1422",
    plot_grid="#293556",
    plot_fg="#e2e8f0",
)

LIGHT_THEME = ThemePalette(
    name="light",
    bg="#f1f5f9",
    panel="#ffffff",
    subpanel="#f8fafc",
    input_bg="#ffffff",
    result_bg="#f8fafc",
    border="#cbd5e1",
    fg="#0f172a",
    fg_dim="#475569",
    accent="#0284c7",
    accent_hover="#0369a1",
    delta="#ea580c",
    wye="#7c3aed",
    gold="#b45309",
    ok="#16a34a",
    warn="#d97706",
    err="#dc2626",
    btn_bg="#e2e8f0",
    btn_fg="#0f172a",
    btn_active="#cbd5e1",
    plot_bg="#ffffff",
    plot_ax_bg="#f8fafc",
    plot_grid="#cbd5e1",
    plot_fg="#0f172a",
)

THEMES: Dict[str, ThemePalette] = {
    "dark": DARK_THEME,
    "light": LIGHT_THEME,
}

FONT_TITLE = ("Segoe UI", 13, "bold")
FONT_SUBTITLE = ("Segoe UI", 9)
FONT_HEAD = ("Segoe UI", 10, "bold")
FONT_BODY = ("Segoe UI", 9)
FONT_SMALL = ("Segoe UI", 8)
FONT_MONO = ("Consolas", 9)
FONT_KPI = ("Segoe UI", 13, "bold")


def apply_ttk_theme(root: tk.Tk, palette: ThemePalette) -> ttk.Style:
    """Configure ttk styles consistently for the selected Dark or Light palette."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    root.configure(bg=palette.bg)

    # Base frame & labels
    style.configure("TFrame", background=palette.bg)
    style.configure("Panel.TFrame", background=palette.panel)
    style.configure("Subpanel.TFrame", background=palette.subpanel)

    style.configure("TLabel", background=palette.bg, foreground=palette.fg, font=FONT_BODY)
    style.configure("Panel.TLabel", background=palette.panel, foreground=palette.fg, font=FONT_BODY)
    style.configure("Dim.TLabel", background=palette.panel, foreground=palette.fg_dim, font=FONT_SMALL)
    style.configure("Head.TLabel", background=palette.panel, foreground=palette.accent, font=FONT_HEAD)
    style.configure("Delta.TLabel", background=palette.panel, foreground=palette.delta, font=FONT_HEAD)
    style.configure("Wye.TLabel", background=palette.panel, foreground=palette.wye, font=FONT_HEAD)
    style.configure("Title.TLabel", background=palette.subpanel, foreground=palette.gold, font=FONT_TITLE)
    style.configure("SubTitle.TLabel", background=palette.subpanel, foreground=palette.fg_dim, font=FONT_SUBTITLE)

    # LabelFrames
    style.configure(
        "Card.TLabelframe",
        background=palette.panel,
        bordercolor=palette.border,
        relief="solid",
        borderwidth=1,
    )
    style.configure(
        "Card.TLabelframe.Label",
        background=palette.panel,
        foreground=palette.accent,
        font=FONT_HEAD,
    )
    style.configure(
        "Delta.TLabelframe",
        background=palette.panel,
        bordercolor=palette.delta,
        relief="solid",
        borderwidth=1,
    )
    style.configure(
        "Delta.TLabelframe.Label",
        background=palette.panel,
        foreground=palette.delta,
        font=FONT_HEAD,
    )
    style.configure(
        "Wye.TLabelframe",
        background=palette.panel,
        bordercolor=palette.wye,
        relief="solid",
        borderwidth=1,
    )
    style.configure(
        "Wye.TLabelframe.Label",
        background=palette.panel,
        foreground=palette.wye,
        font=FONT_HEAD,
    )

    # Notebook tabs
    style.configure(
        "TNotebook",
        background=palette.bg,
        borderwidth=0,
        tabmargins=[4, 4, 4, 0],
    )
    style.configure(
        "TNotebook.Tab",
        background=palette.subpanel,
        foreground=palette.fg_dim,
        padding=[14, 7],
        font=("Segoe UI", 9, "bold"),
        borderwidth=1,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", palette.panel), ("active", palette.btn_bg)],
        foreground=[("selected", palette.accent), ("active", palette.fg)],
        expand=[("selected", [1, 1, 1, 0])],
    )

    # Entry & Combobox
    style.configure(
        "TEntry",
        fieldbackground=palette.input_bg,
        foreground=palette.fg,
        insertcolor=palette.fg,
        bordercolor=palette.border,
        lightcolor=palette.accent,
        darkcolor=palette.border,
        padding=4,
    )
    style.map(
        "TEntry",
        fieldbackground=[("readonly", palette.result_bg), ("disabled", palette.subpanel)],
        foreground=[("readonly", palette.ok), ("disabled", palette.fg_dim)],
    )

    style.configure(
        "TCombobox",
        fieldbackground=palette.input_bg,
        background=palette.btn_bg,
        foreground=palette.fg,
        arrowcolor=palette.fg,
        bordercolor=palette.border,
        padding=3,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", palette.input_bg)],
        foreground=[("readonly", palette.fg)],
        selectbackground=[("readonly", palette.accent)],
        selectforeground=[("readonly", "#ffffff")],
    )
    # Combobox dropdown listbox colors
    root.option_add("*TCombobox*Listbox.background", palette.input_bg)
    root.option_add("*TCombobox*Listbox.foreground", palette.fg)
    root.option_add("*TCombobox*Listbox.selectBackground", palette.accent)
    root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")

    # Buttons
    style.configure(
        "TButton",
        background=palette.btn_bg,
        foreground=palette.btn_fg,
        bordercolor=palette.border,
        padding=[10, 5],
        font=("Segoe UI", 9, "bold"),
    )
    style.map(
        "TButton",
        background=[("active", palette.btn_active), ("pressed", palette.accent)],
        foreground=[("active", palette.fg)],
    )

    style.configure(
        "Accent.TButton",
        background=palette.accent,
        foreground="#ffffff",
        bordercolor=palette.accent,
        padding=[12, 6],
        font=("Segoe UI", 9, "bold"),
    )
    style.map(
        "Accent.TButton",
        background=[("active", palette.accent_hover), ("pressed", palette.accent_hover)],
        foreground=[("active", "#ffffff")],
    )

    style.configure(
        "Delta.TButton",
        background=palette.delta,
        foreground="#111111",
        bordercolor=palette.delta,
        padding=[12, 6],
        font=("Segoe UI", 9, "bold"),
    )
    style.map(
        "Delta.TButton",
        background=[("active", "#f97316")],
    )

    style.configure(
        "Wye.TButton",
        background=palette.wye,
        foreground="#111111",
        bordercolor=palette.wye,
        padding=[12, 6],
        font=("Segoe UI", 9, "bold"),
    )
    style.map(
        "Wye.TButton",
        background=[("active", "#a855f7")],
    )

    # Checkbutton & Radiobutton
    style.configure(
        "TCheckbutton",
        background=palette.panel,
        foreground=palette.fg,
        font=FONT_BODY,
    )
    style.map("TCheckbutton", background=[("active", palette.panel)])
    style.configure(
        "TRadiobutton",
        background=palette.panel,
        foreground=palette.fg,
        font=FONT_BODY,
    )
    style.map("TRadiobutton", background=[("active", palette.panel)])

    # Treeview
    style.configure(
        "Treeview",
        background=palette.result_bg,
        foreground=palette.fg,
        fieldbackground=palette.result_bg,
        bordercolor=palette.border,
        rowheight=24,
        font=FONT_BODY,
    )
    style.configure(
        "Treeview.Heading",
        background=palette.subpanel,
        foreground=palette.accent,
        bordercolor=palette.border,
        font=("Segoe UI", 9, "bold"),
    )
    style.map(
        "Treeview",
        background=[("selected", palette.accent)],
        foreground=[("selected", "#ffffff")],
    )

    # Scrollbar & Panedwindow
    style.configure(
        "Vertical.TScrollbar",
        background=palette.btn_bg,
        troughcolor=palette.subpanel,
        bordercolor=palette.border,
        arrowcolor=palette.fg,
    )
    style.configure(
        "Horizontal.TScrollbar",
        background=palette.btn_bg,
        troughcolor=palette.subpanel,
        bordercolor=palette.border,
        arrowcolor=palette.fg,
    )
    style.configure("TPanedwindow", background=palette.bg)
    style.configure("Sash", sashthickness=5, gripcount=0)

    return style


def style_matplotlib_figure(fig, axes, palette: ThemePalette) -> None:
    """Apply consistent theme colors to a Matplotlib Figure and its Axes."""
    fig.patch.set_facecolor(palette.plot_bg)
    if not isinstance(axes, (list, tuple)):
        axes_list = [axes]
    else:
        axes_list = list(axes)

    for ax in axes_list:
        if ax is None:
            continue
        ax.set_facecolor(palette.plot_ax_bg)
        ax.tick_params(colors=palette.plot_fg, labelsize=8)
        ax.xaxis.label.set_color(palette.plot_fg)
        ax.yaxis.label.set_color(palette.plot_fg)
        ax.title.set_color(palette.gold if palette.name == "dark" else palette.accent)
        for spine in ax.spines.values():
            spine.set_color(palette.border)
        ax.grid(True, color=palette.plot_grid, linestyle="--", linewidth=0.6, alpha=0.7)
