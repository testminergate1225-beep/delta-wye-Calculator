# DELTA ↔ WYE Converter (Rectangular ↔ Polar)

A compact Tkinter GUI to convert three-phase impedances between Delta (Δ)
and Wye (Y) configurations. Enter impedances in rectangular form (a±jb).
Results are shown in both rectangular (a±jb) and polar (r∠θ) formats.

This release adds a dedicated Polar ↔ Rectangular converter window and a
built-in Complex Calculator supporting Add, Subtract, Multiply and Divide
operations with auto-detection of Rect vs Polar inputs.

## Highlights
- Delta ↔ Wye conversion (rectangular and polar results)
- Polar ↔ Rectangular converter window (separate Toplevel)
- Built-in Complex Calculator: Add / Subtract / Multiply / Divide
	- Supports Rect ∘ Rect, Rect ∘ Polar, Polar ∘ Rect, Polar ∘ Polar
	- Auto-detects input formats (or pick mode manually)
	- Convert calculator result to Polar format with one click
- Input validation for rectangular form (`a±jb`)
- Results rounded/displayed with up to 14-digit precision
- Application icon: `IIEE2.ico` (bundled at project root)

## Installation
Requires Python 3.x and Tkinter (usually included). No external packages.

Windows example (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python main.py
```

Or simply run:

```powershell
python main.py
```

## How to use the Polar ↔ Rect window
- Launch the main app and click the "Polar ↔ Rect / Complex Calculator" button
	in the title bar to open the converter window.
- The Polar ↔ Rect page contains two side-by-side sections:
	- Left: Rectangular → Polar (enter `a±jb`, click Compute)
	- Right: Polar → Rectangular (enter `r∠θ`, click Compute)
- The Complex Calculator (below) accepts two inputs and an Operation.
	Select a Mode or use "Auto Detect" to let the app decide the input type.
	Use "Convert Result → Polar" to show the result in polar form.

## Input Format
- Rectangular: `a±jb` (spaces tolerated). Examples: `3+j4`, `5-j2`, `-2+j1.5`.
- Polar: `r∠θ` (angle in degrees). Example: `5∠30`.

## Files
- `main.py` — GUI and front-end logic (includes Polar↔Rect window and calculator)
- `complex_electrical_calc.py` — arithmetic helpers (add, sub, mult, div)
- `Pol_to_Rec.py`, `Rec_to_Pol.py` — conversion/parsing helpers
- `IIEE2.ico` — application icon (used by main and converter windows)

## Notes & Packaging
- The app prints via the system print handler on Windows using `os.startfile(..., "print")`.
- When packaging with PyInstaller, include the `IIEE2.ico` resource; `resource_path()`
	in `main.py` locates bundled files correctly.

## Changes in this release
- Added Polar ↔ Rect converter window and Complex Calculator.
- Increased numeric precision to 14 digits across conversions and arithmetic.
- Auto-detection of Polar vs Rect inputs and mixed-mode arithmetic.
- Polar window opens larger by default so long inputs are visible.

## License
MIT License
---
Generated/Updated on March 19, 2026.
