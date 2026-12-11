"""Reusable Tkinter/ttk UI components with full Dark/Light theme support."""

from __future__ import annotations

import os
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable, List, Optional, Sequence, Tuple

from ..utils.exporter import export_text_report
from ..utils.theme import FONT_BODY, FONT_HEAD, FONT_KPI, FONT_MONO, FONT_SMALL, ThemePalette


class ScrollableFrame(ttk.Frame):
    """A responsive vertically-scrollable ttk container with smooth mousewheel support."""

    def __init__(self, parent, palette: ThemePalette, **kwargs):
        super().__init__(parent, style="TFrame", **kwargs)
        self._palette = palette

        self.canvas = tk.Canvas(
            self,
            bg=palette.bg,
            highlightthickness=0,
            bd=0,
        )
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas, style="TFrame")

        self._win_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.vbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.vbar.pack(side="right", fill="y")

        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)

        # Mousewheel binding only while pointer is inside this widget
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)
        self.inner.bind("<Enter>", self._bind_wheel)
        self.inner.bind("<Leave>", self._unbind_wheel)

    def _on_inner_configure(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        self.canvas.itemconfigure(self._win_id, width=event.width)

    def _bind_wheel(self, _event=None):
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind_all("<Button-4>", self._on_mousewheel_linux)
        self.canvas.bind_all("<Button-5>", self._on_mousewheel_linux)

    def _unbind_wheel(self, _event=None):
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_mousewheel_linux(self, event):
        delta = -1 if event.num == 4 else 1
        self.canvas.yview_scroll(delta, "units")

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.canvas.configure(bg=palette.bg)


class KPICard(tk.Frame):
    """Compact metric card displaying a key engineering result with accent bar."""

    def __init__(
        self,
        parent,
        title: str,
        value: str = "—",
        subtitle: str = "",
        accent_attr: str = "accent",
        palette: Optional[ThemePalette] = None,
    ):
        super().__init__(parent, bd=1, relief="solid")
        self._accent_attr = accent_attr

        self._bar = tk.Frame(self, width=4)
        self._bar.pack(side="left", fill="y")

        body = tk.Frame(self, padx=8, pady=5)
        body.pack(side="left", fill="both", expand=True)
        self._body = body

        self._title_lbl = tk.Label(body, text=title, font=FONT_SMALL, anchor="w")
        self._title_lbl.pack(fill="x")

        self._val_lbl = tk.Label(body, text=value, font=FONT_KPI, anchor="w")
        self._val_lbl.pack(fill="x")

        self._sub_lbl = tk.Label(body, text=subtitle, font=FONT_SMALL, anchor="w")
        self._sub_lbl.pack(fill="x")

        if palette is not None:
            self.apply_theme(palette)

    def set_value(self, value: str, subtitle: str = "") -> None:
        self._val_lbl.configure(text=value)
        self._sub_lbl.configure(text=subtitle)

    def apply_theme(self, palette: ThemePalette) -> None:
        accent_color = getattr(palette, self._accent_attr, palette.accent)
        self.configure(bg=palette.panel, highlightbackground=palette.border, highlightcolor=palette.border)
        self._bar.configure(bg=accent_color)
        self._body.configure(bg=palette.panel)
        self._title_lbl.configure(bg=palette.panel, fg=palette.fg_dim)
        self._val_lbl.configure(bg=palette.panel, fg=accent_color)
        self._sub_lbl.configure(bg=palette.panel, fg=palette.fg_dim)


class SolutionViewer(ttk.Frame):
    """Step-by-step monospace solution console with Copy, Save TXT, Print, and Clear buttons."""

    def __init__(self, parent, palette: ThemePalette, title: str = "Step-by-Step Solution & Formulas"):
        super().__init__(parent, style="Panel.TFrame")
        self._palette = palette
        self._title = title

        hdr = ttk.Frame(self, style="Panel.TFrame")
        hdr.pack(fill="x", padx=6, pady=(6, 3))

        ttk.Label(hdr, text=title, style="Head.TLabel").pack(side="left")

        btn_bar = ttk.Frame(hdr, style="Panel.TFrame")
        btn_bar.pack(side="right")
        ttk.Button(btn_bar, text="Copy", command=self.copy_text, width=7).pack(side="left", padx=2)
        ttk.Button(btn_bar, text="Save TXT", command=self.save_txt, width=9).pack(side="left", padx=2)
        ttk.Button(btn_bar, text="Print", command=self.print_text, width=7).pack(side="left", padx=2)
        ttk.Button(btn_bar, text="Clear", command=self.clear, width=7).pack(side="left", padx=2)

        body = ttk.Frame(self, style="Panel.TFrame")
        body.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        self.text = tk.Text(
            body,
            wrap="none",
            font=FONT_MONO,
            state="disabled",
            bd=1,
            relief="solid",
            padx=8,
            pady=6,
            height=10,
        )
        yscroll = ttk.Scrollbar(body, orient="vertical", command=self.text.yview)
        xscroll = ttk.Scrollbar(body, orient="horizontal", command=self.text.xview)
        self.text.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)

        self.text.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=1)

        self.apply_theme(palette)

    def set_text(self, content: str) -> None:
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", content)
        self.text.configure(state="disabled")
        self.text.see("1.0")

    def get_text(self) -> str:
        return self.text.get("1.0", "end").strip()

    def clear(self) -> None:
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")

    def copy_text(self) -> None:
        content = self.get_text()
        if not content:
            return
        self.clipboard_clear()
        self.clipboard_append(content)
        self.update()

    def save_txt(self) -> None:
        content = self.get_text()
        if not content:
            messagebox.showinfo("Nothing to Save", "The solution panel is currently empty.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text Report", "*.txt"), ("All Files", "*.*")],
            title="Save Solution Report",
        )
        if not path:
            return
        try:
            export_text_report(path, self._title, content)
            messagebox.showinfo("Saved", f"Report saved to:\n{path}")
        except Exception as exc:
            messagebox.showerror("Save Error", str(exc))

    def print_text(self) -> None:
        content = self.get_text()
        if not content:
            messagebox.showinfo("Nothing to Print", "The solution panel is currently empty.")
            return
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".txt", delete=False, encoding="utf-8"
            ) as fh:
                fh.write(content + "\n")
                tmp_path = fh.name
            if hasattr(os, "startfile"):
                os.startfile(tmp_path, "print")
            else:
                messagebox.showinfo(
                    "Print File Ready",
                    f"Direct OS printing is available on Windows.\nTemporary print file created at:\n{tmp_path}",
                )
        except Exception as exc:
            messagebox.showerror("Print Error", str(exc))

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.text.configure(
            bg=palette.result_bg,
            fg=palette.fg,
            insertbackground=palette.fg,
            highlightbackground=palette.border,
            highlightcolor=palette.accent,
            selectbackground=palette.accent,
            selectforeground="#ffffff",
        )


class SummaryTable(ttk.Frame):
    """Clean multi-column Treeview table for engineering results."""

    def __init__(
        self,
        parent,
        columns: Sequence[Tuple[str, str, int]],
        height: int = 8,
    ):
        super().__init__(parent, style="Panel.TFrame")
        col_ids = [c[0] for c in columns]
        self.tree = ttk.Treeview(
            self,
            columns=col_ids,
            show="headings",
            height=height,
            selectmode="browse",
        )
        for cid, heading, width in columns:
            self.tree.heading(cid, text=heading, anchor="w")
            self.tree.column(cid, width=width, minwidth=60, anchor="w")

        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def set_rows(self, rows: Sequence[Sequence[str]]) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        for row in rows:
            self.tree.insert("", "end", values=tuple(row))

    def clear(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)


def set_entry_readonly(entry: ttk.Entry, value: str) -> None:
    """Safely update a readonly ttk.Entry."""
    entry.configure(state="normal")
    entry.delete(0, "end")
    entry.insert(0, value)
    entry.configure(state="readonly")
