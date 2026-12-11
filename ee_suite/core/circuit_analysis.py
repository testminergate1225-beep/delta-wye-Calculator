"""Advanced AC/DC Circuit Analysis Engine integrated with Delta <-> Wye Networks.

Supported Topologies:
  1. Unbalanced Bridge Network (Wheatstone / AC Bridge) solved via Delta -> Wye reduction
  2. Series-Parallel Network integrating a Delta or Wye converted subnetwork
  3. Three-Phase AC System (Balanced or Unbalanced Delta/Wye Load with Line Impedance)

Provides:
  - Equivalent impedance Z_eq
  - Source and branch currents / node voltages (phasors for AC, scalars for DC)
  - Complex power S = P + jQ, Active Power P, Reactive Power Q, Apparent Power |S|, Power Factor
  - Power Factor Correction shunt capacitor sizing (for lagging AC loads)
  - Voltage & Current phasor dictionaries for Phasor Diagram plotting
  - Detailed step-by-step engineering solution
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .complex_math import (
    format_both,
    format_num,
    format_polar,
    format_rect,
    from_polar,
    parallel,
    to_polar,
)
from .delta_wye import delta_to_wye
from .units import format_eng


@dataclass
class PowerSummary:
    """AC/DC Electrical Power metrics."""

    active_p_w: float
    reactive_q_var: float
    apparent_s_va: float
    power_factor: float
    pf_type: str                     # "Lagging", "Leading", "Unity", "DC"
    phase_angle_deg: float
    # Optional PF correction to target_pf (e.g. 0.95 lagging)
    target_pf: float = 0.95
    qc_required_var: float = 0.0
    c_required_f: float = 0.0


@dataclass
class CircuitAnalysisResult:
    """Unified output of any Circuit Analysis topology."""

    topology: str                    # "bridge", "series_parallel", "three_phase"
    mode: str                        # "AC" or "DC"
    frequency_hz: float
    z_eq_si: complex                 # Equivalent seen by source (per-phase for 3-phase balanced or avg)
    source_voltage_v: complex
    source_current_a: complex
    power: PowerSummary

    # Named phasors for plotting & tables
    voltage_phasors: Dict[str, complex] = field(default_factory=dict)
    current_phasors: Dict[str, complex] = field(default_factory=dict)
    branch_details: List[Tuple[str, str, str, str]] = field(default_factory=list)
    steps_text: str = ""
    summary_rows: List[Tuple[str, str, str]] = field(default_factory=list)


def compute_power_summary(
    v_phasor: complex,
    i_phasor: complex,
    frequency_hz: float,
    mode: str = "AC",
    is_three_phase_total: bool = False,
    s_total_override: Optional[complex] = None,
    v_rms_for_pfc: Optional[float] = None,
    target_pf: float = 0.95,
) -> PowerSummary:
    """Compute P, Q, S, PF, and optional shunt capacitor for PF correction."""
    if s_total_override is not None:
        s_complex = s_total_override
    else:
        s_complex = v_phasor * i_phasor.conjugate()

    p = s_complex.real
    q = 0.0 if mode == "DC" else s_complex.imag
    s_mag = math.hypot(p, q)

    if s_mag < 1e-15:
        pf = 1.0
        phi_deg = 0.0
        pf_type = "DC" if mode == "DC" else "Unity"
    else:
        pf = min(1.0, max(-1.0, p / s_mag))
        phi_deg = math.degrees(math.atan2(q, p))
        if mode == "DC":
            pf_type = "DC"
        elif abs(q) < 1e-9 * s_mag:
            pf_type = "Unity"
        elif q > 0:
            pf_type = "Lagging"
        else:
            pf_type = "Leading"

    qc_req = 0.0
    c_req = 0.0
    if (
        mode == "AC"
        and frequency_hz > 0
        and p > 0
        and q > 0
        and 0.0 < target_pf <= 1.0
        and abs(pf) < target_pf
    ):
        phi1 = math.atan2(q, p)
        phi2 = math.acos(target_pf)
        qc_req = p * (math.tan(phi1) - math.tan(phi2))
        v_ref = v_rms_for_pfc if v_rms_for_pfc is not None else abs(v_phasor)
        if v_ref > 1e-9:
            omega = 2.0 * math.pi * frequency_hz
            # For 3-phase Y-connected bank using V_LL, Q_3ph = omega * C_phase * V_LL^2
            # For 1-phase using V_rms, Q_1ph = omega * C * V^2 -> same formula!
            c_req = qc_req / (omega * v_ref * v_ref)

    return PowerSummary(
        active_p_w=p,
        reactive_q_var=q,
        apparent_s_va=s_mag,
        power_factor=abs(pf),
        pf_type=pf_type,
        phase_angle_deg=phi_deg,
        target_pf=target_pf,
        qc_required_var=qc_req,
        c_required_f=c_req,
    )


def analyze_bridge_network(
    v_source: complex,
    z_series: complex,
    z1: complex,
    z2: complex,
    z3: complex,
    z4: complex,
    z5_bridge: complex,
    mode: str = "AC",
    frequency_hz: float = 60.0,
    target_pf: float = 0.95,
) -> CircuitAnalysisResult:
    """Solve an Unbalanced Bridge Network using Delta -> Wye transformation.

    Topology:
      Source Vs -> Z_series -> Node T (top of bridge)
      Upper Delta: Z1 (T-A), Z2 (T-B), Z5 (A-B)
      Lower arms:  Z3 (A-Gnd), Z4 (B-Gnd)

    Steps:
      1. Convert Upper Delta (Zab=Z5, Zbc=Z2, Zca=Z1) to Wye (Zt, Za, Zb):
           Z_sum = Z1 + Z2 + Z5
           Zt = (Z1 * Z2) / Z_sum
           Za = (Z1 * Z5) / Z_sum
           Zb = (Z2 * Z5) / Z_sum
      2. Series-parallel reduction:
           Z_left  = Za + Z3
           Z_right = Zb + Z4
           Z_par   = Z_left || Z_right
           Z_eq    = Z_series + Zt + Z_par
      3. Recover exact node voltages Va, Vb and all 5 branch currents!
    """
    if mode == "DC":
        v_source = complex(v_source.real, 0.0)
        z_series = complex(z_series.real, 0.0)
        z1 = complex(z1.real, 0.0)
        z2 = complex(z2.real, 0.0)
        z3 = complex(z3.real, 0.0)
        z4 = complex(z4.real, 0.0)
        z5_bridge = complex(z5_bridge.real, 0.0)

    # Convert upper Delta (nodes T, A, B -> edges Z_TA=Z1, Z_TB=Z2, Z_AB=Z5)
    # Using our delta_to_wye(Zab=Z1, Zbc=Z5, Zca=Z2):
    #   Za_out = (Zab*Zca)/sum = (Z1*Z2)/sum -> node T (Zt)
    #   Zb_out = (Zab*Zbc)/sum = (Z1*Z5)/sum -> node A (Zy_a)
    #   Zc_out = (Zbc*Zca)/sum = (Z5*Z2)/sum -> node B (Zy_b)
    dw = delta_to_wye(z1, z5_bridge, z2, unit="Ω")
    zt = dw.za_si
    zy_a = dw.zb_si
    zy_b = dw.zc_si

    z_left = zy_a + z3
    z_right = zy_b + z4
    z_par = parallel(z_left, z_right)
    z_bridge_eq = zt + z_par
    z_eq = z_series + z_bridge_eq

    if abs(z_eq) < 1e-15:
        raise ZeroDivisionError("Total equivalent impedance Z_eq is zero (dead short circuit).")

    i_source = v_source / z_eq
    v_top = v_source - i_source * z_series
    v_star = v_top - i_source * zt

    # Current through lower arms Z3 and Z4 (exact, invariant under Δ->Y!)
    i3 = v_star / z_left if abs(z_left) > 1e-15 else 0j
    i4 = v_star / z_right if abs(z_right) > 1e-15 else 0j

    # Exact node voltages Va and Vb
    v_a = i3 * z3
    v_b = i4 * z4

    # Exact upper and bridge branch currents
    i1 = (v_top - v_a) / z1 if abs(z1) > 1e-15 else 0j
    i2 = (v_top - v_b) / z2 if abs(z2) > 1e-15 else 0j
    i5 = (v_a - v_b) / z5_bridge if abs(z5_bridge) > 1e-15 else 0j

    # KCL sanity check at node T: i_source == i1 + i2
    kcl_err = abs(i_source - (i1 + i2))

    power = compute_power_summary(
        v_source, i_source, frequency_hz, mode=mode, target_pf=target_pf
    )

    fmt_z = lambda z: format_rect(z, 4, pure_real_omit_j=(mode == "DC"))
    fmt_p = lambda z: format_polar(z, 4)

    lines = [
        f"UNBALANCED BRIDGE CIRCUIT ANALYSIS ({mode}"
        + (f", f = {frequency_hz:g} Hz)" if mode == "AC" else ")"),
        "=" * 64,
        "1. GIVEN PARAMETERS",
        f"   Source Vs   = {format_both(v_source, 4, 'V')}",
        f"   Z_series    = {fmt_z(z_series)} Ω",
        f"   Upper Delta : Z1(T-A) = {fmt_z(z1)} Ω,  Z2(T-B) = {fmt_z(z2)} Ω,  Z5(A-B) = {fmt_z(z5_bridge)} Ω",
        f"   Lower Arms  : Z3(A-G) = {fmt_z(z3)} Ω,  Z4(B-G) = {fmt_z(z4)} Ω",
        "",
        "2. STEP 1 — DELTA → WYE REDUCTION OF UPPER TRIANGLE (Z1, Z2, Z5)",
        f"   Z_Σ  = Z1 + Z2 + Z5 = {fmt_z(z1 + z2 + z5_bridge)} Ω",
        f"   Zt   = (Z1·Z2)/Z_Σ  = {fmt_z(zt)} Ω",
        f"   Zy_A = (Z1·Z5)/Z_Σ  = {fmt_z(zy_a)} Ω",
        f"   Zy_B = (Z2·Z5)/Z_Σ  = {fmt_z(zy_b)} Ω",
        "",
        "3. STEP 2 — SERIES / PARALLEL COMBINATION",
        f"   Z_left  = Zy_A + Z3        = {fmt_z(z_left)} Ω",
        f"   Z_right = Zy_B + Z4        = {fmt_z(z_right)} Ω",
        f"   Z_par   = Z_left || Z_right = {fmt_z(z_par)} Ω",
        f"   Z_eq    = Z_series + Zt + Z_par",
        f"           = {format_both(z_eq, 4, 'Ω')}",
        "",
        "4. STEP 3 — SOURCE & BRANCH CURRENTS / NODE VOLTAGES",
        f"   I_source = Vs / Z_eq = {format_both(i_source, 4, 'A')}",
        f"   V_top    = {format_both(v_top, 4, 'V')}",
        f"   V_A      = {format_both(v_a, 4, 'V')}",
        f"   V_B      = {format_both(v_b, 4, 'V')}",
        f"   I1 (T→A) = {fmt_p(i1)} A    |   I2 (T→B) = {fmt_p(i2)} A",
        f"   I3 (A→G) = {fmt_p(i3)} A    |   I4 (B→G) = {fmt_p(i4)} A",
        f"   I5 (A→B) = {fmt_p(i5)} A    (Bridge imbalance current)",
        f"   KCL check |I_s - (I1+I2)| = {kcl_err:.2e} A",
        "",
        "5. POWER ANALYSIS",
        f"   Active Power   P  = {format_eng(power.active_p_w, 'W')}",
        f"   Reactive Power Q  = {format_eng(power.reactive_q_var, 'var')}",
        f"   Apparent Power |S|= {format_eng(power.apparent_s_va, 'VA')}",
        f"   Power Factor   PF = {power.power_factor:.4f} ({power.pf_type}, φ = {power.phase_angle_deg:.2f}°)",
    ]
    if power.qc_required_var > 0:
        lines += [
            f"   PF Correction to {target_pf:.2f} lag:",
            f"     Required Qc = {format_eng(power.qc_required_var, 'var')},  "
            f"Shunt C = {format_eng(power.c_required_f, 'F')}",
        ]

    v_phasors = {"Vs": v_source, "V_top": v_top, "Va": v_a, "Vb": v_b}
    i_phasors = {"Is": i_source, "I1": i1, "I2": i2, "I3": i3, "I4": i4, "I5": i5}
    branch_details = [
        ("Z_eq (Total)", fmt_z(z_eq) + " Ω", fmt_p(v_source) + " V", fmt_p(i_source) + " A"),
        ("Z1 (Top-Left)", fmt_z(z1) + " Ω", fmt_p(v_top - v_a) + " V", fmt_p(i1) + " A"),
        ("Z2 (Top-Right)", fmt_z(z2) + " Ω", fmt_p(v_top - v_b) + " V", fmt_p(i2) + " A"),
        ("Z3 (Bot-Left)", fmt_z(z3) + " Ω", fmt_p(v_a) + " V", fmt_p(i3) + " A"),
        ("Z4 (Bot-Right)", fmt_z(z4) + " Ω", fmt_p(v_b) + " V", fmt_p(i4) + " A"),
        ("Z5 (Bridge A-B)", fmt_z(z5_bridge) + " Ω", fmt_p(v_a - v_b) + " V", fmt_p(i5) + " A"),
    ]
    summary_rows = [
        ("Topology", f"Unbalanced Bridge ({mode})", f"f = {frequency_hz:g} Hz" if mode == "AC" else "DC"),
        ("Z_eq", fmt_z(z_eq) + " Ω", fmt_p(z_eq) + " Ω"),
        ("Source Current Is", fmt_z(i_source) + " A", fmt_p(i_source) + " A"),
        ("Bridge Current I5", fmt_z(i5) + " A", fmt_p(i5) + " A"),
        ("Active Power P", format_eng(power.active_p_w, "W"), ""),
        ("Reactive Power Q", format_eng(power.reactive_q_var, "var"), ""),
        ("Apparent Power |S|", format_eng(power.apparent_s_va, "VA"), ""),
        ("Power Factor", f"{power.power_factor:.4f}", f"{power.pf_type} ({power.phase_angle_deg:.2f}°)"),
    ]

    return CircuitAnalysisResult(
        topology="bridge",
        mode=mode,
        frequency_hz=frequency_hz,
        z_eq_si=z_eq,
        source_voltage_v=v_source,
        source_current_a=i_source,
        power=power,
        voltage_phasors=v_phasors,
        current_phasors=i_phasors,
        branch_details=branch_details,
        steps_text="\n".join(lines),
        summary_rows=summary_rows,
    )


def analyze_series_parallel_with_dw(
    v_source: complex,
    z_series: complex,
    z_shunt: Optional[complex],
    net_type: str,                   # "delta" or "wye"
    z_a_or_ab: complex,
    z_b_or_bc: complex,
    z_c_or_ca: complex,
    mode: str = "AC",
    frequency_hz: float = 60.0,
    target_pf: float = 0.95,
) -> CircuitAnalysisResult:
    """Analyze Source -> Z_series -> (Z_shunt || Converted Δ/Y Network between A & B).

    When a 3-branch Delta (Zab, Zbc, Zca) is connected across terminals A-B (with C floating):
      Z_net_AB = Zab || (Zbc + Zca)
    When a 3-branch Wye (Za, Zb, Zc) is connected across terminals A-B (with C open):
      Z_net_AB = Za + Zb  (and we also show its Delta equivalent via Y->Δ!).
    Wait: Even more usefully, if terminal C is tied to return/B or floating, we compute
    the exact terminal-pair A-B equivalent AND show the converted Δ/Y branch impedances!
    """
    if mode == "DC":
        v_source = complex(v_source.real, 0.0)
        z_series = complex(z_series.real, 0.0)
        z_shunt = complex(z_shunt.real, 0.0) if z_shunt is not None else None
        z_a_or_ab = complex(z_a_or_ab.real, 0.0)
        z_b_or_bc = complex(z_b_or_bc.real, 0.0)
        z_c_or_ca = complex(z_c_or_ca.real, 0.0)

    if net_type.lower() == "delta":
        dw = delta_to_wye(z_a_or_ab, z_b_or_bc, z_c_or_ca, unit="Ω")
        # Between terminals A and B with C floating:
        # In Delta: Zab || (Zbc + Zca)  ==  In Wye: Za + Zb! (Exact algebraic identity!)
        z_net = dw.za_si + dw.zb_si
        net_desc = "Delta (Δ) converted to Wye (Y): Z_AB = Zab || (Zbc+Zca) = Za + Zb"
    else:
        # Wye network across A-B (C floating): Z_AB = Za + Zb
        z_net = z_a_or_ab + z_b_or_bc
        net_desc = "Wye (Y) network across A-B (C open): Z_AB = Za + Zb"

    if z_shunt is not None and abs(z_shunt) > 1e-15:
        z_load_block = parallel(z_shunt, z_net)
    else:
        z_load_block = z_net

    z_eq = z_series + z_load_block
    if abs(z_eq) < 1e-15:
        raise ZeroDivisionError("Total equivalent impedance Z_eq is zero.")

    i_source = v_source / z_eq
    v_series = i_source * z_series
    v_load = v_source - v_series
    i_net = v_load / z_net if abs(z_net) > 1e-15 else 0j
    i_shunt = (
        v_load / z_shunt
        if (z_shunt is not None and abs(z_shunt) > 1e-15)
        else 0j
    )

    power = compute_power_summary(
        v_source, i_source, frequency_hz, mode=mode, target_pf=target_pf
    )

    fmt_z = lambda z: format_rect(z, 4, pure_real_omit_j=(mode == "DC"))
    fmt_p = lambda z: format_polar(z, 4)

    lines = [
        f"SERIES-PARALLEL + DELTA/WYE NETWORK ANALYSIS ({mode}"
        + (f", f = {frequency_hz:g} Hz)" if mode == "AC" else ")"),
        "=" * 64,
        "1. NETWORK CONFIGURATION",
        f"   Source Vs     = {format_both(v_source, 4, 'V')}",
        f"   Z_series      = {fmt_z(z_series)} Ω",
        f"   Z_shunt (par) = {fmt_z(z_shunt) + ' Ω' if z_shunt is not None else 'None (Open)'}",
        f"   Subnetwork    : {net_desc}",
        f"   Z_net (A-B)   = {format_both(z_net, 4, 'Ω')}",
        "",
        "2. SERIES / PARALLEL REDUCTION",
        f"   Z_load = Z_shunt || Z_net = {format_both(z_load_block, 4, 'Ω')}",
        f"   Z_eq   = Z_series + Z_load = {format_both(z_eq, 4, 'Ω')}",
        "",
        "3. VOLTAGES & CURRENTS",
        f"   I_source = Vs / Z_eq   = {format_both(i_source, 4, 'A')}",
        f"   V_series = I_s·Z_ser   = {format_both(v_series, 4, 'V')}",
        f"   V_load   = Vs - V_ser  = {format_both(v_load, 4, 'V')}",
        f"   I_net    = V_load/Z_net= {format_both(i_net, 4, 'A')}",
    ]
    if z_shunt is not None:
        lines.append(f"   I_shunt  = V_load/Z_sh = {format_both(i_shunt, 4, 'A')}")

    lines += [
        "",
        "4. POWER & POWER FACTOR",
        f"   Active Power   P  = {format_eng(power.active_p_w, 'W')}",
        f"   Reactive Power Q  = {format_eng(power.reactive_q_var, 'var')}",
        f"   Apparent Power |S|= {format_eng(power.apparent_s_va, 'VA')}",
        f"   Power Factor   PF = {power.power_factor:.4f} ({power.pf_type}, φ = {power.phase_angle_deg:.2f}°)",
    ]
    if power.qc_required_var > 0:
        lines += [
            f"   PF Correction to {target_pf:.2f} lag:",
            f"     Required Qc = {format_eng(power.qc_required_var, 'var')},  "
            f"Shunt C = {format_eng(power.c_required_f, 'F')}",
        ]

    v_phasors = {"Vs": v_source, "V_ser": v_series, "V_load": v_load}
    i_phasors = {"Is": i_source, "I_net": i_net}
    if z_shunt is not None:
        i_phasors["I_shunt"] = i_shunt

    branch_details = [
        ("Z_eq (Total)", fmt_z(z_eq) + " Ω", fmt_p(v_source) + " V", fmt_p(i_source) + " A"),
        ("Z_series", fmt_z(z_series) + " Ω", fmt_p(v_series) + " V", fmt_p(i_source) + " A"),
        ("Z_net (Δ/Y Block)", fmt_z(z_net) + " Ω", fmt_p(v_load) + " V", fmt_p(i_net) + " A"),
    ]
    if z_shunt is not None:
        branch_details.append(
            ("Z_shunt (Parallel)", fmt_z(z_shunt) + " Ω", fmt_p(v_load) + " V", fmt_p(i_shunt) + " A")
        )

    summary_rows = [
        ("Topology", f"Series-Parallel w/ {net_type.upper()} ({mode})", f"f = {frequency_hz:g} Hz" if mode == "AC" else "DC"),
        ("Z_net (A-B)", fmt_z(z_net) + " Ω", fmt_p(z_net) + " Ω"),
        ("Z_eq (Total)", fmt_z(z_eq) + " Ω", fmt_p(z_eq) + " Ω"),
        ("Source Current Is", fmt_z(i_source) + " A", fmt_p(i_source) + " A"),
        ("Load Voltage V_load", fmt_z(v_load) + " V", fmt_p(v_load) + " V"),
        ("Active Power P", format_eng(power.active_p_w, "W"), ""),
        ("Reactive Power Q", format_eng(power.reactive_q_var, "var"), ""),
        ("Apparent Power |S|", format_eng(power.apparent_s_va, "VA"), ""),
        ("Power Factor", f"{power.power_factor:.4f}", f"{power.pf_type} ({power.phase_angle_deg:.2f}°)"),
    ]

    return CircuitAnalysisResult(
        topology="series_parallel",
        mode=mode,
        frequency_hz=frequency_hz,
        z_eq_si=z_eq,
        source_voltage_v=v_source,
        source_current_a=i_source,
        power=power,
        voltage_phasors=v_phasors,
        current_phasors=i_phasors,
        branch_details=branch_details,
        steps_text="\n".join(lines),
        summary_rows=summary_rows,
    )


def analyze_three_phase_network(
    v_ll_rms: float,
    frequency_hz: float,
    z_line: complex,
    load_connection: str,            # "delta" or "wye"
    z1: complex,                     # Zab (if delta) or Za (if wye)
    z2: complex,                     # Zbc (if delta) or Zb (if wye)
    z3: complex,                     # Zca (if delta) or Zc (if wye)
    four_wire: bool = False,         # Only relevant for Wye load (grounded neutral)
    target_pf: float = 0.95,
) -> CircuitAnalysisResult:
    """Solve a 3-phase positive-sequence (ABC) AC circuit with Delta or Wye load.

    Handles both balanced and unbalanced loads:
      - If load is Delta: converts Δ -> Y to combine cleanly with line impedance Z_line,
        then solves the 3-wire floating-neutral Y network via Millman's theorem, and
        recovers both line currents (Ia, Ib, Ic) AND actual Delta phase currents (Iab, Ibc, Ica)!
      - If load is Wye: solves either 4-wire (VnN = 0) or 3-wire floating neutral (Millman's theorem).
    """
    if v_ll_rms <= 0:
        raise ValueError("Line-to-line voltage V_LL must be positive.")

    v_ph = v_ll_rms / math.sqrt(3.0)
    # Positive sequence ABC phase voltages
    v_an = from_polar(v_ph, 0.0)
    v_bn = from_polar(v_ph, -120.0)
    v_cn = from_polar(v_ph, 120.0)

    is_delta = load_connection.lower() == "delta"
    if is_delta:
        dw = delta_to_wye(z1, z2, z3, unit="Ω")
        za, zb, zc = dw.za_si, dw.zb_si, dw.zc_si
        use_four_wire = False  # Equivalent Y of a Delta has a floating virtual neutral
    else:
        za, zb, zc = z1, z2, z3
        use_four_wire = four_wire

    za_tot = z_line + za
    zb_tot = z_line + zb
    zc_tot = z_line + zc

    for name, zt in (("Phase A", za_tot), ("Phase B", zb_tot), ("Phase C", zc_tot)):
        if abs(zt) < 1e-15:
            raise ZeroDivisionError(f"Total impedance for {name} is zero (short circuit).")

    if use_four_wire:
        v_nn = 0.0 + 0.0j
    else:
        ya = 1.0 / za_tot
        yb = 1.0 / zb_tot
        yc = 1.0 / zc_tot
        y_sum = ya + yb + yc
        if abs(y_sum) < 1e-15:
            raise ZeroDivisionError("Singular 3-wire neutral admittance sum (Y_a + Y_b + Y_c = 0).")
        v_nn = (v_an * ya + v_bn * yb + v_cn * yc) / y_sum

    # Line currents
    i_a = (v_an - v_nn) / za_tot
    i_b = (v_bn - v_nn) / zb_tot
    i_c = (v_cn - v_nn) / zc_tot
    i_n = i_a + i_b + i_c

    # Load terminal voltages (referenced to source neutral n)
    v_An = v_an - i_a * z_line
    v_Bn = v_bn - i_b * z_line
    v_Cn = v_cn - i_c * z_line

    # Load line-to-line voltages
    v_AB = v_An - v_Bn
    v_BC = v_Bn - v_Cn
    v_CA = v_Cn - v_An

    # Total 3-phase source complex power & load complex power
    s_source = v_an * i_a.conjugate() + v_bn * i_b.conjugate() + v_cn * i_c.conjugate()
    s_load = v_An * i_a.conjugate() + v_Bn * i_b.conjugate() + v_Cn * i_c.conjugate()
    s_loss = s_source - s_load

    power = compute_power_summary(
        v_an,
        i_a,
        frequency_hz,
        mode="AC",
        is_three_phase_total=True,
        s_total_override=s_source,
        v_rms_for_pfc=v_ll_rms,
        target_pf=target_pf,
    )

    fmt_z = lambda z: format_rect(z, 4)
    fmt_p = lambda z: format_polar(z, 4)

    lines = [
        f"THREE-PHASE AC CIRCUIT ANALYSIS (ABC Sequence, f = {frequency_hz:g} Hz)",
        "=" * 64,
        "1. SOURCE & LINE PARAMETERS",
        f"   V_LL (Source) = {v_ll_rms:.3f} V   (V_ph = {v_ph:.3f} V)",
        f"   Van = {fmt_p(v_an)} V   |  Vbn = {fmt_p(v_bn)} V   |  Vcn = {fmt_p(v_cn)} V",
        f"   Z_line = {fmt_z(z_line)} Ω / phase",
        f"   Load Connection = {'Delta (Δ) → Converted to Eq. Y' if is_delta else ('Wye (Y, 4-Wire Grounded)' if use_four_wire else 'Wye (Y, 3-Wire Floating Neutral)')}",
        "",
        "2. PER-PHASE EQUIVALENT WYE IMPEDANCES",
        f"   Za = {fmt_z(za)} Ω    Zb = {fmt_z(zb)} Ω    Zc = {fmt_z(zc)} Ω",
        f"   Neutral shift V_Nn = {format_both(v_nn, 4, 'V')}",
        "",
        "3. LINE CURRENTS",
        f"   Ia = {format_both(i_a, 4, 'A')}",
        f"   Ib = {format_both(i_b, 4, 'A')}",
        f"   Ic = {format_both(i_c, 4, 'A')}",
        f"   In = Ia + Ib + Ic = {fmt_p(i_n)} A",
        "",
        "4. LOAD TERMINAL VOLTAGES (LINE-TO-LINE)",
        f"   V_AB = {fmt_p(v_AB)} V",
        f"   V_BC = {fmt_p(v_BC)} V",
        f"   V_CA = {fmt_p(v_CA)} V",
    ]

    branch_details = [
        ("Phase A Line", fmt_z(za_tot) + " Ω", fmt_p(v_An) + " V", fmt_p(i_a) + " A"),
        ("Phase B Line", fmt_z(zb_tot) + " Ω", fmt_p(v_Bn) + " V", fmt_p(i_b) + " A"),
        ("Phase C Line", fmt_z(zc_tot) + " Ω", fmt_p(v_Cn) + " V", fmt_p(i_c) + " A"),
    ]

    if is_delta:
        i_ab = v_AB / z1 if abs(z1) > 1e-15 else 0j
        i_bc = v_BC / z2 if abs(z2) > 1e-15 else 0j
        i_ca = v_CA / z3 if abs(z3) > 1e-15 else 0j
        lines += [
            "",
            "5. DELTA LOAD PHASE CURRENTS",
            f"   Iab = V_AB / Zab = {fmt_p(i_ab)} A",
            f"   Ibc = V_BC / Zbc = {fmt_p(i_bc)} A",
            f"   Ica = V_CA / Zca = {fmt_p(i_ca)} A",
        ]
        branch_details += [
            ("Delta Zab", fmt_z(z1) + " Ω", fmt_p(v_AB) + " V", fmt_p(i_ab) + " A"),
            ("Delta Zbc", fmt_z(z2) + " Ω", fmt_p(v_BC) + " V", fmt_p(i_bc) + " A"),
            ("Delta Zca", fmt_z(z3) + " Ω", fmt_p(v_CA) + " V", fmt_p(i_ca) + " A"),
        ]

    lines += [
        "",
        "6. THREE-PHASE POWER SUMMARY",
        f"   Total Source Active Power   P_s  = {format_eng(s_source.real, 'W')}",
        f"   Total Source Reactive Power Q_s  = {format_eng(s_source.imag, 'var')}",
        f"   Total Source Apparent Power |S_s|= {format_eng(abs(s_source), 'VA')}",
        f"   Total Load Power            S_L  = {format_eng(s_load.real, 'W')} + j {format_eng(s_load.imag, 'var')}",
        f"   Line Losses (3-phase)       P_loss = {format_eng(s_loss.real, 'W')}",
        f"   Source Power Factor         PF   = {power.power_factor:.4f} ({power.pf_type}, φ = {power.phase_angle_deg:.2f}°)",
    ]
    if power.qc_required_var > 0:
        lines += [
            f"   3-Phase PF Correction to {target_pf:.2f} lag (Y-connected bank):",
            f"     Total Qc = {format_eng(power.qc_required_var, 'var')},  "
            f"C_per_phase (Y) = {format_eng(power.c_required_f, 'F')}",
        ]

    v_phasors = {"Van": v_an, "Vbn": v_bn, "Vcn": v_cn}
    i_phasors = {"Ia": i_a, "Ib": i_b, "Ic": i_c}

    summary_rows = [
        ("Topology", f"3-Phase AC ({load_connection.upper()} Load)", f"f = {frequency_hz:g} Hz"),
        ("Source V_LL", f"{v_ll_rms:.3f} V", f"V_ph = {v_ph:.3f} V"),
        ("Line Current Ia", fmt_z(i_a) + " A", fmt_p(i_a) + " A"),
        ("Line Current Ib", fmt_z(i_b) + " A", fmt_p(i_b) + " A"),
        ("Line Current Ic", fmt_z(i_c) + " A", fmt_p(i_c) + " A"),
        ("Total Active Power P", format_eng(power.active_p_w, "W"), ""),
        ("Total Reactive Power Q", format_eng(power.reactive_q_var, "var"), ""),
        ("Total Apparent Power |S|", format_eng(power.apparent_s_va, "VA"), ""),
        ("Power Factor", f"{power.power_factor:.4f}", f"{power.pf_type} ({power.phase_angle_deg:.2f}°)"),
    ]

    return CircuitAnalysisResult(
        topology="three_phase",
        mode="AC",
        frequency_hz=frequency_hz,
        z_eq_si=za_tot,
        source_voltage_v=v_an,
        source_current_a=i_a,
        power=power,
        voltage_phasors=v_phasors,
        current_phasors=i_phasors,
        branch_details=branch_details,
        steps_text="\n".join(lines),
        summary_rows=summary_rows,
    )
