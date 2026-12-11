# DELTA ↔ WYE & Electrical Engineering Suite (v2.0.0) — Complete User Manual

Welcome to the complete user manual for **DELTA ↔ WYE & Electrical Engineering Suite v2.0.0** (by Engr. APF). This guide explains every feature, engineering formula, workflow, input format, export option, and troubleshooting step so electrical engineers, educators, and students can get full value from the software.

---

## Table of Contents

1. [Getting Started & Workspace Overview](#1-getting-started--workspace-overview)
2. [Impedance & Complex Number Input Syntax](#2-impedance--complex-number-input-syntax)
3. [Tab 1: Enhanced Delta ↔ Wye Converter](#3-tab-1-enhanced-delta--wye-converter)
4. [Tab 2: Advanced Circuit Analysis & Phasors](#4-tab-2-advanced-circuit-analysis--phasors)
5. [Tab 3: Electrical Transient Calculator (RL / RC / RLC)](#5-tab-3-electrical-transient-calculator-rl--rc--rlc)
6. [Tab 4: Transmission Line Simulator (Receiving → Sending)](#6-tab-4-transmission-line-simulator-receiving--sending)
7. [Tab 5: Polar ↔ Rectangular & Complex Calculator](#7-tab-5-polar--rectangular--complex-calculator)
8. [Cross-Module Integration Workflows](#8-cross-module-integration-workflows)
9. [Sessions, Exporting Reports & Printing](#9-sessions-exporting-reports--printing)
10. [Theme, Plot Navigation & Keyboard Shortcuts](#10-theme-plot-navigation--keyboard-shortcuts)
11. [Troubleshooting & Error Reference](#11-troubleshooting--error-reference)

---

## 1. Getting Started & Workspace Overview

### Launching the Application
- **Standalone Windows Executable:** Double-click `dist\DeltaWyeConverter.exe`. No Python installation or external libraries are required on the target Windows PC.
- **From Python Source:** Run `python main.py` from an environment containing `numpy` and `matplotlib`.

### Window Anatomy
1. **Menu Bar (Top):**
   - **File:** Save Session (`.dwproj`), Load Session (`.dwproj`), Export Active Tab to PDF, Export All Modules to CSV, Exit.
   - **View:** Toggle Dark / Light Theme.
   - **Help:** Input Format Guide and About dialog.
2. **Quick-Action Toolbar:** One-click buttons for `💾 Save Session`, `📂 Load Session`, `📄 Export PDF`, `📊 Export CSV`, and `☀ Light Theme` / `🌙 Dark Theme`.
3. **Module Tabs (Notebook):** Five specialized electrical engineering workspaces numbered `1` through `5`.
4. **Resizable Split Panes:** Every calculation tab uses a draggable sash separating the scrollable **Input Controls** (left) from the **KPI Cards, Schematics/Graphs, Tables, and Step-by-Step Solution** (right). Drag the divider to suit laptop (`1280×720`) or widescreen (`4K`) displays.
5. **Status Bar (Bottom):** Displays live operation status, saved filenames, and shortcut reminders.

---

## 2. Impedance & Complex Number Input Syntax

Every impedance, voltage phasor, or complex operand field across the suite uses the same tolerant engineering parser. You may enter values in **any** of the following formats:

| Format | Description | Valid Examples |
| :--- | :--- | :--- |
| **Pure Resistive / Real** | Pure resistance $R$ (or DC voltage) | `30`, `4.75`, `-2.5`, `1.2e3` |
| **Pure Reactive / Imag** | Pure inductive ($+jX_L$) or capacitive ($-jX_C$) | `j15`, `-j20.5`, `+j8`, `12j`, `j`, `-j` |
| **Rectangular ($R \pm jX$)** | Standard EE notation (`j` before or after magnitude) | `12 + j9`, `18-j6`, `3+4j`, `-2.5 + j1.25` |
| **Polar ($r \angle \theta^\circ$)** | Magnitude and phase angle in **degrees** | `25∠36.87`, `120<0`, `10@-45°`, `5∠-120 deg` |

**Notes:**
- Spaces around `+`, `-`, `∠`, `<`, `@`, and `j` are ignored automatically.
- Both `j` and `i` are accepted for the imaginary unit; Unicode `−` and `°` are normalized automatically.
- Angles in polar form are always in **degrees** and displayed normalized to $(-180^\circ, 180^\circ]$.

---

## 3. Tab 1: Enhanced Delta ↔ Wye Converter

Converts three-terminal impedance networks bidirectionally between **Delta ($\Delta$)** and **Wye ($Y$ / Star)** configurations for both pure resistive (DC) and complex (AC) networks.

### Controls & Options
- **Direction:** Switch between `Delta (Δ) → Wye (Y)` and `Wye (Y) → Delta (Δ)`.
- **Balanced Network ($Z_1 = Z_2 = Z_3$):** Locks the 2nd and 3rd input fields to mirror the 1st field automatically, displaying the balanced identity ($Z_Y = Z_\Delta / 3$ or $Z_\Delta = 3 Z_Y$).
- **Real-Time Auto-Calc:** Enabled by default—recalculates results, KPIs, schematic labels, and step-by-step derivations automatically ~180 ms after typing. Uncheck to compute only when pressing **Compute** or `Enter`.
- **Unit:** Select `mΩ`, `Ω`, `kΩ`, or `MΩ`.
- **Decimals:** Choose `2`, `3`, `4`, or `6` decimal places.
- **Preset:** Quickly load textbook examples (`Unbalanced AC`, `Balanced 3Φ Inductive`, `Balanced Pure Resistive`, `Unbalanced Resistive`, `Capacitive Polar Input`).
- **Swap Results ↔ Input:** Copies the computed results into the input fields and flips the conversion direction—ideal for verifying round-trip equivalence.

### Engineering Formulas Used
- **Delta → Wye:**
  $$Z_\Sigma = Z_{AB} + Z_{BC} + Z_{CA}$$
  $$Z_A = \frac{Z_{AB} Z_{CA}}{Z_\Sigma}, \qquad Z_B = \frac{Z_{AB} Z_{BC}}{Z_\Sigma}, \qquad Z_C = \frac{Z_{BC} Z_{CA}}{Z_\Sigma}$$
- **Wye → Delta:**
  $$Z_P = Z_A Z_B + Z_B Z_C + Z_C Z_A$$
  $$Z_{AB} = \frac{Z_P}{Z_C}, \qquad Z_{BC} = \frac{Z_P}{Z_A}, \qquad Z_{CA} = \frac{Z_P}{Z_B}$$

### Live Vector Schematic & KPI Cards
- The **Schematic Canvas** renders Delta ($\Delta$, orange) on the left and Wye ($Y$, violet) on the right with a directional arrow indicating the active transformation. Every branch updates live with both rectangular and polar values.
- **KPI Cards** report: Network Classification (`Balanced`/`Unbalanced` & `Pure Resistive`/`Complex AC`), Intermediate value ($Z_\Sigma$ or $Z_P$), and Round-Trip Inverse Error ($\max|\Delta Z|$ in $\Omega$).

### Worked Example (Unbalanced AC Delta → Wye)
1. Select **Delta (Δ) → Wye (Y)**, Unit **`Ω`**, uncheck **Balanced Network**.
2. Enter `Zab = 12 + j9`, `Zbc = 15 + j12`, `Zca = 18 - j6`.
3. Observe immediately:
   - $Z_\Sigma = 45 + j15~\Omega$ ($47.4342 \angle 18.435^\circ~\Omega$)
   - $Z_a = 5.4000 + j0.2000~\Omega$, $Z_b = 2.7000 + j5.1000~\Omega$, $Z_c = 6.9000 + j0.7000~\Omega$
   - Round-trip verification error $< 10^{-14}~\Omega$.

---

## 4. Tab 2: Advanced Circuit Analysis & Phasors

Performs complete **AC (Phasor)** and **DC (Resistive)** steady-state circuit analysis integrated with Delta/Wye networks, complete with dual **Phasor Diagrams**, branch voltage/current tables, complex power analysis, and **Power Factor Correction (PFC)**.

### Supported Topologies
1. **Unbalanced Bridge ($\Delta \to Y$ Reduction):**
   - Models a source $V_s$ through $Z_{\text{series}}$ feeding a 5-branch bridge: upper triangle $Z_1$ (Top–A), $Z_2$ (Top–B), bridge $Z_5$ (A–B), and lower arms $Z_3$ (A–Gnd), $Z_4$ (B–Gnd).
   - Automatically converts the upper Delta $(Z_1, Z_2, Z_5)$ into an equivalent Wye $(Z_t, Z_{yA}, Z_{yB})$, reduces the left and right arms in series-parallel, and recovers exact node voltages $V_A, V_B$ and all 5 branch currents (including bridge imbalance current $I_5$) with a KCL check.
2. **Series-Parallel + $\Delta/Y$ Subnetwork:**
   - Models $V_s \to Z_{\text{series}} \to \big(Z_{\text{shunt}} \parallel Z_{\text{net}}\big)$ where $Z_{\text{net}}$ is a 3-branch Delta or Wye network across terminals A–B (leave `Z_shunt` blank for no shunt branch).
3. **3-Phase System (Line + $\Delta/Y$ Load):**
   - Positive-sequence (`ABC`) 3-phase AC system with line-to-line voltage $V_{LL}$, per-phase line impedance $Z_{\text{line}}$, and balanced or unbalanced $\Delta$ or $Y$ load.
   - Supports **3-wire floating neutral** (exact neutral-shift voltage $V_{Nn}$ via Millman's theorem) and **4-wire grounded neutral** (for Wye loads). For Delta loads, recovers both line currents ($I_a, I_b, I_c$) and internal Delta phase currents ($I_{ab}, I_{bc}, I_{ca}$).

### Power & Power Factor Correction (PFC)
- Computes Complex Power $\mathbf{S} = \mathbf{V}\mathbf{I}^* = P + jQ$ (or $\sum \mathbf{V}_{\text{ph}}\mathbf{I}_{\text{line}}^*$ for 3-phase), Active Power $P$ (W/kW/MW), Reactive Power $Q$ (var/kvar/Mvar), Apparent Power $|S|$ (VA/kVA/MVA), and Power Factor $\text{PF} = \cos\phi$ (`Lagging`, `Leading`, `Unity`, or `DC`).
- When an AC load is lagging below your **Target PF (PFC)** (default `0.95`), the tool automatically calculates the required capacitive reactive power $Q_C = P(\tan\phi_1 - \tan\phi_2)$ and shunt capacitance $C = Q_C / (\omega V^2)$.

### Reading the Outputs
- **Phasor Diagram Sub-Tab:** Side-by-side polar plots for Voltage Phasors (left) and Current Phasors (right) with magnitude/angle legends and interactive zoom/save toolbar.
- **Branch Table Sub-Tab:** Every element's impedance $Z$, voltage drop $V$, and current $I$.
- **Step-by-Step Solution Sub-Tab:** Full written derivation suitable for homework, lab reports, or design packages.

---

## 5. Tab 3: Electrical Transient Calculator (RL / RC / RLC)

Solves first- and second-order linear transient circuits using **exact closed-form analytical equations** (zero numerical integration drift) and plots time-domain voltage and current waveforms.

### Supported Circuits & Excitations
- **Circuit Types:** `Series RL`, `Series RC`, `Series RLC`, and `Parallel RLC` (current-source driven).
- **Excitation Modes:**
  - **Step:** Constant DC source applied at $t = 0^+$ with arbitrary initial conditions $i_L(0^-)$ and $v_C(0^-)$.
  - **Source-Free (Natural):** Zero external source ($V_s = 0$ or $I_s = 0$); energy decays purely from initial stored magnetic/electric energy.
  - **Switching:** Two-stage transient where a switch event occurs at $t = t_{sw}$, changing the source to **Post-Switch Source** and/or resistance to **Post-Switch $R_2$**, while strictly enforcing physical continuity $i_L(t_{sw}^+) = i_L(t_{sw}^-)$ and $v_C(t_{sw}^+) = v_C(t_{sw}^-)$.

### Automatic Damping Classification (RLC)
- Computes Neper frequency $\alpha$, undamped natural frequency $\omega_0 = 1/\sqrt{LC}$, damping ratio $\zeta = \alpha/\omega_0$, and characteristic roots $s_1, s_2$:
  - **Overdamped ($\zeta > 1$):** Two distinct real negative roots.
  - **Critically Damped ($\zeta = 1$):** Repeated real root ($s_1 = s_2 = -\alpha$).
  - **Underdamped ($0 < \zeta < 1$):** Complex conjugate roots $s_{1,2} = -\alpha \pm j\omega_d$ with damped oscillation frequency $\omega_d = \sqrt{\omega_0^2 - \alpha^2}$ and percent overshoot calculation.

### Importing Delta/Wye Impedances
In the **Import From Delta ↔ Wye Network** panel:
1. Pick any branch (`Za`, `Zb`, `Zc`, `Zab`, `Zbc`, `Zca`) from your latest Tab 1 calculation.
2. Enter the base AC frequency $f$ (e.g., `60` Hz).
3. Click **Extract R, L/C from Δ↔Y**. The tool extracts $R = \operatorname{Re}(Z)$ and automatically computes $L = X/(2\pi f)$ if inductive ($X > 0$) or $C = -1/(2\pi f X)$ if capacitive ($X < 0$), then runs the transient simulation immediately.

---

## 6. Tab 4: Transmission Line Simulator (Receiving → Sending)

A full three-phase positive-sequence transmission line simulator operating from **known receiving-end conditions to required sending-end conditions**, complete with ABCD parameter cascading for end transformers and Delta/Wye networks.

### Step-by-Step Usage
1. **Choose a Preset or Enter Line Constants:**
   - Built-in presets cover 69 kV Short, 138 kV Medium-π, 230 kV Long Exact, and 500 kV EHV Ferranti Demo lines.
   - Or manually specify **Line Length** (`km` or `mi`), **Frequency $f$** (`Hz`), and per-km parameters: resistance $r$ ($\Omega$/km), inductance $L$ (mH/km), capacitance $C$ ($\mu$F/km), and shunt conductance $g$ ($\mu$S/km).
2. **Select the Transmission Line Model:**
   - **Short Line ($< 80$ km):** Neglects shunt capacitance ($A = D = 1, B = Z, C = 0$).
   - **Medium Line — Nominal-π ($80\text{–}250$ km):** Splits shunt admittance $Y/2$ at each end ($A = D = 1 + YZ/2, B = Z, C = Y(1 + YZ/4)$).
   - **Medium Line — Nominal-T ($80\text{–}250$ km):** Splits series impedance $Z/2$ on each side of midpoint $Y$ ($A = D = 1 + YZ/2, B = Z(1 + YZ/4), C = Y$).
   - **Long Line — Exact Distributed (Hyperbolic):** Exact wave propagation ($A = D = \cosh(\gamma l)$, $B = Z_c\sinh(\gamma l)$, $C = \frac{1}{Z_c}\sinh(\gamma l)$ where $\gamma = \sqrt{zy}$ and $Z_c = \sqrt{z/y}$).
   - **Long Line — Approx Distributed (Series):** Two-term Taylor distributed approximation ($A = D = 1 + \frac{YZ}{2} + \frac{(YZ)^2}{24}$, $B = Z(1 + \frac{YZ}{6})$, $C = Y(1 + \frac{YZ}{6})$).
3. **Enter Receiving-End Conditions (Load Bus):**
   - Specify receiving-end line-to-line voltage $V_R$ (`V` or `kV`), taken as the $0^\circ$ phase reference.
   - Pick one of three load entry modes:
     - **`P_R + PF`:** 3-phase active power ($W, kW, MW$) + power factor (`Lagging`, `Leading`, or `Unity`).
     - **`S_R + PF`:** 3-phase apparent power ($VA, kVA, MVA$) + power factor.
     - **`Load Z_L`:** Per-branch complex load impedance in `wye` or `delta` (Delta loads are converted automatically via $Z_Y = Z_\Delta / 3$).
4. **(Optional) Insert Sending-End and/or Receiving-End Networks:**
   - Use the **Sending End** and **Receiving End** sub-tabs under *Optional End Networks*:
     - **None (Direct Connection):** Bare transmission line.
     - **Transformer:** Specify primary/secondary line-to-line voltages ($V_1, V_2$ in kV), vector group (`Y-Y (0°)`, `Δ-Δ (0°)`, `Δ-Y (+30°)`, `Y-Δ (-30°)`), and series impedance $Z_{tx}$ referred to the line side ($\Omega$/phase).
     - **Delta / Wye Series Impedance:** Insert a series impedance block (e.g., series compensation capacitor or reactor) specified in `wye` or `delta`, or click **Import from Δ↔Y Tab**.
     - **Delta / Wye Shunt Compensation:** Insert a shunt reactor or capacitor bank at either end (e.g., shunt reactor to mitigate Ferranti voltage rise on lightly loaded EHV lines).
   - All stages cascade via exact two-port ABCD multiplication:
     $$M_{\text{total}} = M_{\text{send}} \cdot M_{\text{line}} \cdot M_{\text{recv}}$$
5. **Click `Compute Sending End (Recv → Send)`** and inspect:
   - **6 KPI Cards:** Sending Voltage $V_S$ (LL & angle $\delta$), Sending Current $I_S$, Sending Power $S_S$ & $\text{PF}_S$, Voltage Regulation $\text{VR}\%$ (with **FERRANTI EFFECT!** indicator when $|V_R| > |V_S|$ or $\text{VR}\% < 0$), Efficiency $\eta\%$ & $P_{\text{loss}}$, and **Surge Impedance Loading (SIL)** ($V_{R,LL}^2 / |Z_c|$ and load-to-SIL ratio).
   - **Line Schematic & V/I Profile Sub-Tab:** Top panel draws an annotated single-line diagram showing all active buses, transformers/Δ-Y blocks, and power flows; bottom panel plots continuous $|V_{LL}(x)|$ (kV, left axis) and $|I(x)|$ (A, right axis) from Sending End ($x=0$) to Receiving End ($x=l$).
   - **ABCD & Bus Table Sub-Tab:** Tabular breakdown of ABCD matrices and bus states.
   - **Step-by-Step Solution Sub-Tab:** Full propagation constants ($\gamma = \alpha + j\beta$, wavelength $\lambda$, electrical length $\beta l$), ABCD reciprocity check ($AD - BC = 1$), bus-by-bus solution, and performance metrics.

---

## 7. Tab 5: Polar ↔ Rectangular & Complex Calculator

A dedicated fast utility for everyday phasor arithmetic:
- **Rectangular → Polar:** Enter `a ± jb` (e.g., `3 + j4`) and press `Enter` or **Convert → Polar**.
- **Polar → Rectangular:** Enter `r ∠ θ` (e.g., `10∠30`) and press `Enter` or **Convert → Rect**.
- **Complex Number Calculator:** Auto-detects Rectangular, Polar, or Real format for both operands independently and supports `+`, `-`, `*`, `/`, and **`|| (Parallel)`** ($Z_1 \parallel Z_2 = \frac{Z_1 Z_2}{Z_1 + Z_2}$), outputting both rectangular and polar forms up to 12 decimal places.
- **History Tape:** Keeps a scrollable, copyable, printable log of your last 40 calculations.

---

## 8. Cross-Module Integration Workflows

You do not need to re-type impedances when moving between tools:
1. Convert a network in **Tab 1 (Delta ↔ Wye Converter)**.
2. Click one of the three bridge buttons under *Send Converted Network To Other Modules*:
   - **`Circuit Analysis →`** switches to Tab 2 and loads the converted network directly into the active topology (Bridge, Series-Parallel, or 3-Phase Load) and solves it.
   - **`Transient Calc →`** switches to Tab 3, extracts $R$ and $L$ or $C$ from the selected branch at base frequency $f$, and simulates the time-domain response.
   - **`Transmission Line →`** switches to Tab 4, attaches the branch impedance as a Receiving-End Delta/Wye network, and re-runs the transmission line simulation.
3. Conversely, Tabs 2, 3, and 4 also include **Import Δ/Y** buttons to pull the latest Tab 1 result on demand.

---

## 9. Sessions, Exporting Reports & Printing

### Save & Load Complete Workspaces (`.dwproj`)
- Click **`💾 Save Session`** (or press `Ctrl+S`) to save every tab's inputs, unit selections, active tab, and theme into a human-readable JSON `.dwproj` file.
- Click **`📂 Load Session`** (or press `Ctrl+O`) to restore a saved session instantaneously.

### Exporting Results
- **Export Active Tab to PDF (`📄 Export PDF`):** Generates a clean, multi-page A4 engineering PDF report containing a title banner, structured summary table, paginated step-by-step derivations, **and high-DPI embedded Matplotlib figures** (Phasor Diagram, Transient Waveforms, or Transmission Line Schematic + V/I Profile).
- **Export All Modules to CSV (`📊 Export CSV`):** Exports summary tables from all calculated tabs into a single UTF-8 Excel-ready `.csv` spreadsheet.
- **Per-Tab Solution Toolbar:** Every `Step-by-Step Solution` panel includes dedicated **`Copy`** (clipboard), **`Save TXT`** (formatted text report), **`Print`** (sends to the default Windows printer), and **`Clear`** buttons.

---

## 10. Theme, Plot Navigation & Keyboard Shortcuts

### Dark / Light Theme
Click **`☀ Light Theme`** / **`🌙 Dark Theme`** in the toolbar (or press `Ctrl+T`) to switch themes live across all forms, tables, vector schematics, and Matplotlib graphs.

### Interactive Matplotlib Toolbar
Below every plot (Phasor Diagram, Transient Waveforms, Transmission Line Profile) is a standard Matplotlib navigation bar allowing you to:
- **Home** (reset view), **Back / Forward**, **Pan**, **Zoom-to-Rectangle**, **Configure Subplots**, and **Save Plot Image** (PNG/SVG/PDF).

### Keyboard Shortcuts
| Shortcut | Action |
| :--- | :--- |
| `Ctrl + S` | Save Session (`.dwproj`) |
| `Ctrl + O` | Load Session (`.dwproj`) |
| `Ctrl + T` | Toggle Dark / Light Theme |
| `Enter` | Trigger immediate computation inside any active input field |

---

## 11. Troubleshooting & Error Reference

| Message / Symptom | Cause | How to Fix |
| :--- | :--- | :--- |
| `Singular Delta network: Zab + Zbc + Zca = 0` | The sum of the three Delta impedances equals zero (series resonance around the Delta loop). | Adjust reactance or resistance values so $Z_{AB} + Z_{BC} + Z_{CA} \neq 0$. |
| `Cannot convert Wye -> Delta when branch Zx = 0 Ω` | One of the Wye branches is a dead short ($0~\Omega$), causing division by zero in $Z_P / Z_x$. | Enter a non-zero branch impedance (e.g., `1e-6` if approximating a near-short). |
| `Invalid impedance/complex format` | Unrecognized characters or malformed expression. | Use `R`, `R+jX`, `R-jX`, `jX`, or `r∠θ` (e.g., `12+j9`, `25∠-30`). |
| `Receiving-end power factor must be in (0, 1]` | PF entered as `0`, negative, or `> 1` (e.g., `92` instead of `0.92`). | Enter power factor as a decimal between `0.01` and `1.0`. |
| `FERRANTI EFFECT!` shown on Transmission Line | Lightly loaded long line or leading PF load causes receiving-end voltage to exceed sending-end voltage ($|V_R| > |V_S|$). | Expected physical behavior on long EHV lines; test adding a **Delta/Wye Shunt Reactor** at the Receiving End to bring voltage down! |
| Windows SmartScreen warning on `.exe` | Unsigned PyInstaller executable on a new Windows machine. | Click **More info → Run anyway**, or rebuild locally from source using `DeltaWyeConverter.spec`. |
