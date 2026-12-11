# DELTA ↔ WYE Converter & Electrical Engineering Suite (v2.0.0)

A professional Windows desktop application built with Python 3, Tkinter/ttk, NumPy, and Matplotlib for Star-Delta impedance conversion, AC/DC circuit analysis, electrical transient simulation, and receiving-to-sending transmission line analysis.

> 📖 **Full Documentation:** See [USER_MANUAL.md](USER_MANUAL.md) for the complete user manual, formulas, worked examples, workflows, keyboard shortcuts, and troubleshooting guide.

---

## Key Modules & Features

### 1. Enhanced DELTA ↔ WYE Converter
- Bidirectional conversion (**Delta → Wye** and **Wye → Delta**)
- Supports pure resistive (`30`), pure reactive (`j15`, `-j20`), rectangular (`12+j9`), and polar (`25∠-30°`) formats
- **Balanced** (synchronized) and **Unbalanced** network modes
- **Real-time live calculation** with step-by-step formulas and round-trip numerical accuracy verification
- **Dynamic vector schematic** updating instantaneously with rectangular and polar branch values
- One-click **Send To** buttons to push converted networks directly into Circuit Analysis, Transient Calculator, or Transmission Line Simulator

### 2. Advanced AC/DC Circuit Analysis & Phasor Diagrams
- **Unbalanced Bridge Network** solved via Δ → Y transformation and series-parallel reduction
- **Series-Parallel + Δ/Y Subnetwork** solver
- **3-Phase AC System** (balanced & unbalanced Δ/Y loads, 3-wire floating neutral via Millman's theorem & 4-wire grounded neutral)
- **Phasor Diagram** visualization for voltage & current phasors
- **Power Analysis**: Active ($P$), Reactive ($Q$), Apparent ($|S|$), Power Factor (lag/lead/unity), and **Power Factor Correction** shunt capacitor sizing

### 3. Electrical Transient Calculator (RL / RC / RLC)
- Exact closed-form analytical solutions for **Series RL**, **Series RC**, **Series RLC**, and **Parallel RLC**
- Supports **Step Response**, **Source-Free (Natural) Response**, and **Two-Stage Switching Transients** ($t = t_{sw}$)
- Automatic classification of **Overdamped**, **Critically Damped**, and **Underdamped** regimes with roots ($s_1, s_2$), $\alpha$, $\omega_0$, $\omega_d$, $\zeta$, overshoot %, and 2% settling time
- **Delta/Wye Network Import** to extract $R$ and $L$ or $C$ from complex impedance $Z = R + jX$ at frequency $f$
- Interactive dual-panel voltage & current time-domain waveforms

### 4. Transmission Line Simulator (Receiving End → Sending End)
- Computes sending-end voltage ($V_S$), current ($I_S$), power ($P_S, Q_S, S_S, \text{PF}_S$), losses, and efficiency ($\eta$) from receiving-end conditions ($P_R + \text{PF}$, $S_R + \text{PF}$, or load impedance $Z_L$)
- Supports **Short Line**, **Medium Nominal-π**, **Medium Nominal-T**, **Long Exact Distributed (Hyperbolic)**, and **Long Approximate Distributed (Series)** models
- Full **ABCD Parameters** with reciprocity check ($AD - BC = 1$), **Voltage Regulation (VR%)** with **Ferranti Effect** detection, and **Surge Impedance Loading (SIL)**
- Optional **Sending-End and/or Receiving-End Networks**: Power Transformers (turns ratio, vector group `Y-Y / Δ-Y / Y-Δ / Δ-Δ`, series $Z_{tx}$) or **Delta/Wye Series/Shunt Networks** combined via exact ABCD matrix cascading ($M_{\text{tot}} = M_S M_L M_R$)
- Visual **Single-Line Diagram** + continuous **Voltage & Current Profile** along the transmission line length

### 5. Polar ↔ Rectangular & Complex Number Calculator
- Instant Rectangular ↔ Polar conversion and mixed-mode arithmetic (`+`, `-`, `*`, `/`, `||` parallel) with auto-detection

### General Features
- Modern **Dark / Light Theme** toggle (`Ctrl+T`)
- Comprehensive unit selectors (`V/kV`, `A/kA`, `W/kW/MW`, `Ω/kΩ/MΩ`, `mH/H`, `µF/mF`, `km/mi`, `µs/ms/s`)
- **Save / Load Session** projects (`.dwproj` JSON) (`Ctrl+S` / `Ctrl+O`)
- **Export Reports** to **PDF** (including embedded plots), **CSV**, and **TXT**

---

## Project Structure

```text
delta-wye-Calculator/
├── main.py                         # Application entry point
├── DeltaWyeConverter.spec          # PyInstaller one-file Windows build spec
├── DeltaWyeConverter_Installer.iss # Optional Inno Setup 6 Windows installer script
├── IIEE2.ico                       # Bundled application icon
├── requirements.txt                # Python dependencies (numpy, matplotlib, pyinstaller)
├── USER_MANUAL.md                  # Complete user manual & worked examples
├── ee_suite/
│   ├── core/                       # Engineering calculation engines (delta_wye, circuit, transients, transmission_line, units, complex_math)
│   ├── ui/                         # Tkinter/ttk tabs, widgets, vector schematics, and main window shell
│   └── utils/                      # Dark/Light theme, JSON session persistence, TXT/CSV/PDF exporters
├── tests/
│   └── test_engineering_math.py    # 18 automated unit, accuracy, export, and GUI tests
└── dist/
    └── DeltaWyeConverter.exe       # Standalone Windows executable (output of PyInstaller)
```

---

## Running from Source

### Prerequisites
- **Windows 10 / 11 (64-bit)** (also runs on Linux/macOS with Python + Tk installed)
- **Python 3.10 – 3.13** with Tkinter included (the official Windows installer from [python.org](https://www.python.org/downloads/) includes Tkinter by default — ensure **"tcl/tk and IDLE"** is checked during installation).

### Setup & Launch (Windows PowerShell)
```powershell
# 1. Create and activate an isolated virtual environment
python -m venv .venv_win
.\.venv_win\Scripts\Activate.ps1

# 2. Upgrade pip and install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 3. Launch the application
python main.py
```

### Running the Automated Test Suite
```powershell
.\.venv_win\Scripts\python.exe tests\test_engineering_math.py
```

---

## How to Build the Standalone Windows `.exe`

The application is packaged into a single, self-contained Windows executable (`dist\DeltaWyeConverter.exe`) using **PyInstaller**. Follow the steps below on Windows (or via WSL invoking Windows Python).

### Step 1: Prepare a Clean Windows Virtual Environment
Building inside a dedicated virtual environment keeps the `.exe` small and avoids bundling unrelated packages from your global Python installation.

```powershell
# Open PowerShell in the project root directory
python -m venv .venv_win
.\.venv_win\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
```

> Verify Tkinter is present before building:
> ```powershell
> python -c "import tkinter, numpy, matplotlib; print('Environment OK')"
> ```

### Step 2: Build with the Provided PyInstaller `.spec` File (Recommended)
`DeltaWyeConverter.spec` is pre-configured to:
- Bundle `IIEE2.ico` into the executable and window icon
- Include required hidden imports (`matplotlib.backends.backend_tkagg`, `matplotlib.backends.backend_pdf`, `PIL._tkinter_finder`)
- Exclude unnecessary heavy GUI toolkits (`PyQt5/6`, `PySide`, `wx`, `scipy`, `pandas`, `IPython`) to minimize executable size
- Build a pure windowed GUI executable (`console=False`, no background terminal window)

Run:
```powershell
pyinstaller --clean --noconfirm DeltaWyeConverter.spec
```

#### Alternative: Equivalent Direct PyInstaller CLI Command
If you prefer building without the `.spec` file:
```powershell
pyinstaller --noconfirm --clean --onefile --windowed ^
  --name DeltaWyeConverter ^
  --icon IIEE2.ico ^
  --add-data "IIEE2.ico;." ^
  --hidden-import matplotlib.backends.backend_tkagg ^
  --hidden-import matplotlib.backends.backend_pdf ^
  --hidden-import PIL._tkinter_finder ^
  --exclude-module PyQt5 --exclude-module PyQt6 ^
  --exclude-module PySide2 --exclude-module PySide6 ^
  --exclude-module scipy --exclude-module pandas ^
  main.py
```

### Step 3: Locate and Verify the Generated `.exe`
When the build finishes, your standalone executable is located at:
```text
dist\DeltaWyeConverter.exe
```

Verify it launches cleanly:
```powershell
.\dist\DeltaWyeConverter.exe
```

You can copy `dist\DeltaWyeConverter.exe` to any other 64-bit Windows PC and run it directly — no Python installation is needed.

### Step 4 (Optional): Build a Windows Setup Installer with Inno Setup 6
If you want a traditional Start Menu / Desktop shortcut installer (`installer\DeltaWyeConverter_Setup_v2.0.0.exe`):
1. Install [Inno Setup 6](https://jrsoftware.org/isinfo.php).
2. Ensure `dist\DeltaWyeConverter.exe` is already built (Step 2).
3. Open `DeltaWyeConverter_Installer.iss` in Inno Setup IDE and press **F9**, or run from PowerShell:
   ```powershell
   iscc DeltaWyeConverter_Installer.iss
   ```

### Build Troubleshooting Tips
- **Building from WSL (Ubuntu on Windows):** PyInstaller builds executables for the OS of the Python interpreter running it. Do **not** use Linux `/usr/bin/python3` to build a Windows `.exe`; invoke the Windows venv interpreter instead:
  ```bash
  ".venv_win/Scripts/pyinstaller.exe" --clean --noconfirm DeltaWyeConverter.spec < /dev/null
  ```
- **Icon not showing in Taskbar/Title Bar:** Confirm `IIEE2.ico` exists in the project root before running PyInstaller; `resource_path()` in `ee_suite/ui/app.py` resolves it automatically inside `sys._MEIPASS`.
- **Slow first startup (2–4 seconds):** Normal for `--onefile` PyInstaller executables because they extract compressed binaries to a temporary directory before launching. For instant startup at the cost of a folder instead of a single file, switch to `--onedir`.
- **Windows Defender / SmartScreen notice:** Unsigned PyInstaller executables may prompt Windows SmartScreen on other machines. Click **More info → Run anyway** or sign the binary with a code-signing certificate (`signtool.exe`).

---

## Contributing
Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) for environment setup, architecture boundaries, electrical engineering & numerical accuracy standards, testing requirements, and pull request guidelines.

## License
MIT License — Copyright (C) 2026 Engr. APF.
