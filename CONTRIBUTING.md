# Contributing to DELTA ↔ WYE & Electrical Engineering Suite

Thank you for your interest in contributing to **DELTA ↔ WYE & Electrical Engineering Suite**! Whether you are fixing a bug, adding a new electrical engineering calculation module, improving plots/schematics, or refining packaging and documentation, this guide explains how the codebase is structured and how to submit high-quality contributions.

---

## Table of Contents

1. [Development Environment Setup](#1-development-environment-setup)
2. [Architecture & Module Boundaries](#2-architecture--module-boundaries)
3. [Electrical Engineering & Numerical Standards](#3-electrical-engineering--numerical-standards)
4. [How to Add a New Calculator Tab or Feature](#4-how-to-add-a-new-calculator-tab-or-feature)
5. [GUI & Styling Conventions](#5-gui--styling-conventions)
6. [Testing & Verification](#6-testing--verification)
7. [PyInstaller Packaging Checklist](#7-pyinstaller-packaging-checklist)
8. [Git Workflow & Pull Request Process](#8-git-workflow--pull-request-process)
9. [Suggested Roadmap & Contribution Ideas](#9-suggested-roadmap--contribution-ideas)

---

## 1. Development Environment Setup

### Prerequisites
- **Python 3.10 – 3.13** (64-bit) with **Tkinter** (`tcl/tk`) installed
- **Git**
- **Windows 10/11** (required if building or testing the Windows `.exe` with PyInstaller)

### Clone & Install (Windows PowerShell)
```powershell
git clone https://github.com/testminergate1225-beep/delta-wye-Calculator.git
cd delta-wye-Calculator

python -m venv .venv_win
.\.venv_win\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
```

Verify your setup:
```powershell
python tests\test_engineering_math.py
python main.py
```

> **Developing from WSL (Ubuntu on Windows)?**  
> Keep `.venv_win` created with Windows `python.exe` so Tkinter, Matplotlib TkAgg, and PyInstaller run natively on Windows via WSL interop (append `< /dev/null` when invoking `.exe` binaries from bash).

---

## 2. Architecture & Module Boundaries

The project enforces a strict three-layer architecture inside `ee_suite/`:

```text
ee_suite/
├── core/       # Pure Python + NumPy math engines (NO tkinter / GUI imports!)
├── utils/      # Theme palettes, JSON session I/O, TXT/CSV/PDF exporters
└── ui/         # Tkinter/ttk tabs, reusable widgets, Canvas schematics, main shell
```

### Key Architectural Rules
1. **`ee_suite/core/` must stay 100% GUI-free.** Never import `tkinter`, `messagebox`, or `matplotlib.backends.backend_tkagg` inside `core/`. Every calculation function must take clean Python/NumPy values, return a typed `@dataclass` result, and raise descriptive `ValueError` or `ZeroDivisionError` exceptions on invalid or singular inputs.
2. **Legacy compatibility files** (`complex_electrical_calc.py`, `Pol_to_Rec.py`, `Rec_to_Pol.py`) remain at the repository root for backward compatibility with v1.x scripts. New features should live inside `ee_suite/`.
3. **Every tab in `ee_suite/ui/` implements a standard lifecycle interface** so the main shell (`ee_suite/ui/app.py`) can coordinate theming, sessions, and exporting uniformly:
   - `apply_theme(palette: ThemePalette) -> None`
   - `get_state() -> Dict[str, Any]`
   - `set_state(state: Dict[str, Any]) -> None`
   - `get_export_data() -> Tuple[str, Sequence[Tuple[str, str, str]], str, Sequence[Figure]]`

---

## 3. Electrical Engineering & Numerical Standards

Accuracy and numerical stability are top priorities for this suite. All new or modified calculations must follow these conventions:

- **Internal SI Units:** Convert user inputs to base SI units immediately via `ee_suite.core.units.to_si()` (Volts, Amperes, Ohms, Siemens, Watts, vars, VA, Henries, Farads, Hz, Seconds; `km` for transmission line length). Convert back only for display.
- **Complex & Phasor Conventions:**
  - Always use `ee_suite.core.complex_math.parse_complex()` so fields consistently accept pure real (`30`), pure imaginary (`j15`), rectangular (`12+j9`), and polar (`25∠-30°`) inputs.
  - Complex power uses the standard IEEE passive sign convention: $\mathbf{S} = \mathbf{V}\mathbf{I}^* = P + jQ$ (positive $Q$ = inductive / lagging PF; negative $Q$ = capacitive / leading PF).
  - Three-phase voltages default to positive sequence (`ABC`: $0^\circ, -120^\circ, +120^\circ$) with RMS line-to-line inputs converted via $V_{\text{ph}} = V_{LL} / \sqrt{3}$.
- **Singularity & Stability Guards:**
  - Guard all complex divisions with magnitude tolerance (`abs(denom) < 1e-15`) and raise clear domain-specific `ZeroDivisionError` messages (e.g., series resonance around a Delta loop or parallel resonance).
  - Prefer closed-form analytical solutions (e.g., hyperbolic $\cosh(\gamma l)/\sinh(\gamma l)$ for long lines, exact roots for RLC transients) over coarse numerical approximations.
- **Step-by-Step Transparency:** Every result dataclass should include a human-readable `steps_text` (showing formulas, substitutions, and verification checks like KCL/KVL/reciprocity) and structured `summary_rows` for CSV/PDF export.

---

## 4. How to Add a New Calculator Tab or Feature

Follow this checklist when introducing a new engineering module (e.g., *Symmetrical Components / Fault Analysis*):

1. **Create the Core Engine:** Add `ee_suite/core/<module>.py` with typed input/output `@dataclass` models, pure math functions, `steps_text`, and `summary_rows`.
2. **Add Unit Tests First or Alongside:** Add thorough test cases in `tests/test_engineering_math.py` cross-checking against textbook analytical benchmarks or independent matrix solvers (e.g., `numpy.linalg.solve`).
3. **Create the GUI Tab:** Add `ee_suite/ui/tab_<module>.py` inheriting from `ttk.Frame`:
   - Place input forms inside a `ScrollableFrame` on the left pane of a horizontal `ttk.PanedWindow`.
   - Place KPI cards (`KPICard`), plots/tables (`SummaryTable`), and `SolutionViewer` on the right pane.
   - Implement `apply_theme()`, `get_state()`, `set_state()`, and `get_export_data()`.
4. **Register in the Main Shell (`ee_suite/ui/app.py`):**
   - Instantiate the tab inside `_build_tabs()`, add it to `self.tabs` and `self.notebook`.
   - Wire `get_state()` / `set_state()` keys inside `save_session_dialog()` and `load_session_dialog()`.
   - Optionally add cross-tab **Send To / Import** hooks if the module consumes impedances from Tab 1.
5. **Update Documentation:** Document the new tab in `USER_MANUAL.md` and `README.md`.

---

## 5. GUI & Styling Conventions

- **Theme Compatibility:** Always style widgets using ttk styles (`Panel.TFrame`, `Card.TLabelframe`, `Accent.TButton`, etc.) and update raw `tk` widgets (`tk.Canvas`, `tk.Text`, `tk.Label`) inside `apply_theme(palette)` using `ThemePalette` attributes (`palette.bg`, `palette.panel`, `palette.fg`, `palette.accent`, etc.). Test both **Dark** and **Light** modes before submitting.
- **Matplotlib Embedding:**
  - Always use the object-oriented `matplotlib.figure.Figure` API — **never** `matplotlib.pyplot` (`plt`) inside GUI modules (to prevent global state leaks and memory issues in Tkinter).
  - Call `style_matplotlib_figure(fig, axes, palette)` so plots match the active theme cleanly.
  - Attach `NavigationToolbar2Tk` below plots for zoom, pan, and image saving.
- **Responsive Design:** Ensure every tab remains usable down to `1020×640` by placing tall input forms inside `ScrollableFrame` and using `weight` cleanly on `PanedWindow` and grid columns.
- **Bundled Assets:** Resolve any external file path (icons, data files) using `resource_path()` from `ee_suite/ui/app.py` so it works identically from source and inside a frozen PyInstaller `_MEIPASS` bundle.

---

## 6. Testing & Verification

Run the full automated suite before opening a PR:

```powershell
.\.venv_win\Scripts\python.exe tests\test_engineering_math.py
```

Your changes must:
- Keep all existing tests passing (currently 18 tests across complex math, Δ↔Y, circuit analysis, transients, transmission lines, exporters/sessions, and full GUI smoke test).
- Add new unit tests covering both normal operating points and edge cases (e.g., zero/singular impedances, leading vs. lagging PF, critically damped boundaries, unit scaling).
- Pass a manual visual check in both **Dark** and **Light** themes, including resizing the window and exporting a PDF and CSV report.

---

## 7. PyInstaller Packaging Checklist

If your PR adds new dependencies, Matplotlib backends, or bundled data files:

1. Update `requirements.txt`.
2. Update `datas` or `hiddenimports` in `DeltaWyeConverter.spec` if PyInstaller cannot auto-discover a dynamic import.
3. Rebuild cleanly and verify the standalone `.exe` starts without errors:
   ```powershell
   .\.venv_win\Scripts\pyinstaller.exe --clean --noconfirm DeltaWyeConverter.spec
   .\dist\DeltaWyeConverter.exe
   ```
4. Do **not** commit temporary `build/` files or `.venv_win/` directories (these are ignored via `.gitignore`). Only update `dist/DeltaWyeConverter.exe` during official versioned releases.

---

## 8. Git Workflow & Pull Request Process

1. **Fork & Branch:** Create a descriptive feature or bugfix branch off `main`:
   - `feat/symmetrical-components`
   - `fix/polar-negative-angle-parsing`
   - `docs/transmission-line-examples`
2. **Keep Commits Focused:** Use clear, imperative commit messages (e.g., `Add shunt reactor preset to transmission line simulator`).
3. **Open a Pull Request** including:
   - A concise summary of what changed and why.
   - References to textbook formulas or standards for any new engineering calculation.
   - Test output from `tests/test_engineering_math.py`.
   - Screenshots (Dark & Light theme) for any GUI or plotting changes.

### Reporting Bugs
When opening an issue, please include:
- App version (`Help → About`) and whether you ran from source or `DeltaWyeConverter.exe`.
- Exact input values, selected units, and tab/model settings (or attach the exported `.dwproj` session file).
- Expected engineering result vs. actual output or error message.

---

## 9. Suggested Roadmap & Contribution Ideas

Looking for a place to start? High-impact areas welcoming contributions include:
- **Per-Unit (p.u.) System Converter & Base Changer** (changing impedance bases across multi-voltage power networks).
- **Symmetrical Components & Unbalanced Fault Calculator** (SLG, LL, DLG, and 3-phase bolted faults).
- **AC Frequency Response / Bode Plots** (magnitude dB and phase vs. frequency for RLC & Δ/Y filter networks).
- **Transmission Line Circle Diagrams** (Sending/Receiving-end power circle diagrams & thermal/stability limits).
- **Interactive Circuit Schematic Renderer** for Tab 2 (dynamic Bridge and 3-Phase Canvas diagrams matching Tab 1's live schematic).
- **Undo/Redo & Multi-Case Comparison Overlay** on Transient and Transmission Line plots.

Thank you for helping make this electrical engineering suite stronger and more accurate!
