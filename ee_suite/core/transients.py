"""Electrical Transient Analysis Engine (RL, RC, Series RLC, Parallel RLC).

Features:
  - Exact closed-form analytical solutions (zero numerical integration drift)
  - Supports Step Response, Source-Free (Natural) Response, and Two-Stage Switching Transients
  - All three RLC damping regimes: Overdamped, Critically Damped, Underdamped
  - Helper to convert Delta/Wye complex impedance Z = R + jX at frequency f into R, L, or C
  - Computes key time-domain metrics (tau, alpha, omega_0, omega_d, zeta, peak, overshoot, settling time)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from .units import auto_scale_time, format_eng


@dataclass
class TransientResult:
    """Complete time-domain transient simulation output."""

    circuit_type: str                 # "series_rl", "series_rc", "series_rlc", "parallel_rlc"
    excitation: str                   # "step", "natural", "switching"
    t: np.ndarray                     # Time vector [s]
    primary_v: np.ndarray             # Primary voltage trace [V] (v_L for RL, v_C for RC/RLC, v_node for par RLC)
    primary_v_label: str
    secondary_v: Optional[np.ndarray] # Secondary voltage trace [V] (v_R for RL/RC, v_L for series RLC)
    secondary_v_label: str
    tertiary_v: Optional[np.ndarray]  # Optional third voltage trace (v_R for series RLC)
    tertiary_v_label: str
    current: np.ndarray               # Main current [A] (i(t) for series, i_L(t) for parallel RLC)
    current_label: str
    extra_currents: Dict[str, np.ndarray] = field(default_factory=dict)

    # Characteristic parameters
    tau_s: Optional[float] = None
    alpha: Optional[float] = None
    omega_0: Optional[float] = None
    omega_d: Optional[float] = None
    zeta: Optional[float] = None
    damping_regime: str = "First-Order"
    roots_str: str = ""
    peak_val: float = 0.0
    peak_time_s: float = 0.0
    overshoot_pct: float = 0.0
    settling_time_s: Optional[float] = None
    t_switch_s: Optional[float] = None

    steps_text: str = ""
    summary_rows: List[Tuple[str, str, str]] = field(default_factory=list)


def extract_rlc_from_impedance(
    z_si: complex, frequency_hz: float = 60.0
) -> Tuple[float, Optional[float], Optional[float], str]:
    """Convert a complex impedance Z = R + jX (at frequency f) into R, L, or C.

    Returns (R_ohm, L_henry_or_None, C_farad_or_None, suggested_circuit_type).
    """
    r = max(0.0, z_si.real)
    x = z_si.imag
    omega = 2.0 * math.pi * frequency_hz
    if omega <= 0:
        raise ValueError("Base frequency must be positive to extract L or C from reactance X.")

    if x > 1e-12:
        l_val = x / omega
        return r, l_val, None, "series_rl"
    if x < -1e-12:
        c_val = -1.0 / (omega * x)
        return r, None, c_val, "series_rc"
    return r, None, None, "series_rl"


def _solve_rl_segment(
    t_local: np.ndarray, r: float, l: float, vs: float, i0: float
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact solution for Series RL on t_local >= 0."""
    if r <= 0:
        # Purely inductive ramp
        i_t = i0 + (vs / l) * t_local
        v_r = np.zeros_like(t_local)
        v_l = np.full_like(t_local, vs)
        return i_t, v_r, v_l

    tau = l / r
    i_inf = vs / r
    exp_term = np.exp(-t_local / tau)
    i_t = i_inf + (i0 - i_inf) * exp_term
    v_r = r * i_t
    v_l = vs - v_r
    return i_t, v_r, v_l


def _solve_rc_segment(
    t_local: np.ndarray, r: float, c: float, vs: float, v0: float
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact solution for Series RC on t_local >= 0."""
    tau = r * c
    exp_term = np.exp(-t_local / tau)
    v_c = vs + (v0 - vs) * exp_term
    v_r = vs - v_c
    i_t = v_r / r
    return i_t, v_c, v_r


def _solve_series_rlc_segment(
    t_local: np.ndarray, r: float, l: float, c: float, vs: float, v0: float, i0: float
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, dict]:
    """Exact analytical solution for Series RLC on t_local >= 0.

    Returns (i_t, v_c, v_l, v_r, meta).
    """
    alpha = r / (2.0 * l)
    omega_0 = 1.0 / math.sqrt(l * c)
    zeta = alpha / omega_0
    dv0 = i0 / c
    e0 = v0 - vs  # initial error v_c(0) - v_inf

    meta: dict = {
        "alpha": alpha,
        "omega_0": omega_0,
        "zeta": zeta,
        "omega_d": None,
    }

    if zeta > 1.0 + 1e-7:
        # Overdamped
        root_disc = math.sqrt(max(0.0, alpha * alpha - omega_0 * omega_0))
        s1 = -alpha + root_disc
        s2 = -alpha - root_disc
        a1 = (dv0 - s2 * e0) / (s1 - s2)
        a2 = e0 - a1
        e1 = np.exp(s1 * t_local)
        e2 = np.exp(s2 * t_local)
        v_c = vs + a1 * e1 + a2 * e2
        dv_c = a1 * s1 * e1 + a2 * s2 * e2
        meta["regime"] = "Overdamped (ζ > 1)"
        meta["roots_str"] = f"s₁ = {s1:.4g} s⁻¹,  s₂ = {s2:.4g} s⁻¹"
        meta["eq_str"] = (
            f"v_C(t) = {vs:.4g} + ({a1:.4g})e^({s1:.4g}t) + ({a2:.4g})e^({s2:.4g}t)  V"
        )
    elif abs(zeta - 1.0) <= 1e-7:
        # Critically damped
        a1 = e0
        a2 = dv0 + alpha * e0
        exp_t = np.exp(-alpha * t_local)
        v_c = vs + (a1 + a2 * t_local) * exp_t
        dv_c = (a2 - alpha * (a1 + a2 * t_local)) * exp_t
        meta["regime"] = "Critically Damped (ζ = 1)"
        meta["roots_str"] = f"s₁ = s₂ = {-alpha:.4g} s⁻¹"
        meta["eq_str"] = (
            f"v_C(t) = {vs:.4g} + ({a1:.4g} + {a2:.4g}·t)e^({-alpha:.4g}t)  V"
        )
    else:
        # Underdamped (includes lossless zeta == 0)
        omega_d = math.sqrt(max(0.0, omega_0 * omega_0 - alpha * alpha))
        b1 = e0
        b2 = (dv0 + alpha * e0) / omega_d if omega_d > 1e-15 else 0.0
        exp_t = np.exp(-alpha * t_local)
        cos_t = np.cos(omega_d * t_local)
        sin_t = np.sin(omega_d * t_local)
        v_c = vs + exp_t * (b1 * cos_t + b2 * sin_t)
        dv_c = exp_t * (
            (-alpha * b1 + omega_d * b2) * cos_t
            + (-alpha * b2 - omega_d * b1) * sin_t
        )
        meta["omega_d"] = omega_d
        meta["regime"] = "Undamped (ζ = 0)" if alpha < 1e-12 else "Underdamped (0 < ζ < 1)"
        meta["roots_str"] = f"s₁,₂ = {-alpha:.4g} ± j{omega_d:.4g} s⁻¹"
        meta["eq_str"] = (
            f"v_C(t) = {vs:.4g} + e^({-alpha:.4g}t)[{b1:.4g}cos({omega_d:.4g}t) "
            f"+ {b2:.4g}sin({omega_d:.4g}t)]  V"
        )

    i_t = c * dv_c
    v_r = r * i_t
    v_l = vs - v_r - v_c
    return i_t, v_c, v_l, v_r, meta


def _solve_parallel_rlc_segment(
    t_local: np.ndarray, r: float, l: float, c: float, i_src: float, v0: float, i_l0: float
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, dict]:
    """Exact analytical solution for Parallel RLC driven by current source I_src.

    State equations:
      dv/dt = (I_src - v/R - i_L) / C
      di_L/dt = v / L
      => d²i_L/dt² + (1/(RC)) di_L/dt + (1/(LC)) i_L = I_src / (LC)
    Returns (v_node, i_l, i_r, i_c, meta).
    """
    alpha = 1.0 / (2.0 * r * c)
    omega_0 = 1.0 / math.sqrt(l * c)
    zeta = alpha / omega_0
    di_l0 = v0 / l
    e0 = i_l0 - i_src

    meta: dict = {
        "alpha": alpha,
        "omega_0": omega_0,
        "zeta": zeta,
        "omega_d": None,
    }

    if zeta > 1.0 + 1e-7:
        root_disc = math.sqrt(max(0.0, alpha * alpha - omega_0 * omega_0))
        s1 = -alpha + root_disc
        s2 = -alpha - root_disc
        a1 = (di_l0 - s2 * e0) / (s1 - s2)
        a2 = e0 - a1
        e1 = np.exp(s1 * t_local)
        e2 = np.exp(s2 * t_local)
        i_l = i_src + a1 * e1 + a2 * e2
        di_l = a1 * s1 * e1 + a2 * s2 * e2
        meta["regime"] = "Overdamped (ζ > 1)"
        meta["roots_str"] = f"s₁ = {s1:.4g} s⁻¹,  s₂ = {s2:.4g} s⁻¹"
        meta["eq_str"] = (
            f"i_L(t) = {i_src:.4g} + ({a1:.4g})e^({s1:.4g}t) + ({a2:.4g})e^({s2:.4g}t)  A"
        )
    elif abs(zeta - 1.0) <= 1e-7:
        a1 = e0
        a2 = di_l0 + alpha * e0
        exp_t = np.exp(-alpha * t_local)
        i_l = i_src + (a1 + a2 * t_local) * exp_t
        di_l = (a2 - alpha * (a1 + a2 * t_local)) * exp_t
        meta["regime"] = "Critically Damped (ζ = 1)"
        meta["roots_str"] = f"s₁ = s₂ = {-alpha:.4g} s⁻¹"
        meta["eq_str"] = (
            f"i_L(t) = {i_src:.4g} + ({a1:.4g} + {a2:.4g}·t)e^({-alpha:.4g}t)  A"
        )
    else:
        omega_d = math.sqrt(max(0.0, omega_0 * omega_0 - alpha * alpha))
        b1 = e0
        b2 = (di_l0 + alpha * e0) / omega_d if omega_d > 1e-15 else 0.0
        exp_t = np.exp(-alpha * t_local)
        cos_t = np.cos(omega_d * t_local)
        sin_t = np.sin(omega_d * t_local)
        i_l = i_src + exp_t * (b1 * cos_t + b2 * sin_t)
        di_l = exp_t * (
            (-alpha * b1 + omega_d * b2) * cos_t
            + (-alpha * b2 - omega_d * b1) * sin_t
        )
        meta["omega_d"] = omega_d
        meta["regime"] = "Underdamped (0 < ζ < 1)"
        meta["roots_str"] = f"s₁,₂ = {-alpha:.4g} ± j{omega_d:.4g} s⁻¹"
        meta["eq_str"] = (
            f"i_L(t) = {i_src:.4g} + e^({-alpha:.4g}t)[{b1:.4g}cos({omega_d:.4g}t) "
            f"+ {b2:.4g}sin({omega_d:.4g}t)]  A"
        )

    v_node = l * di_l
    i_r = v_node / r
    i_c = i_src - i_r - i_l
    return v_node, i_l, i_r, i_c, meta


def simulate_transient(
    circuit_type: str,
    excitation: str,
    r_ohm: float,
    l_henry: float = 0.0,
    c_farad: float = 0.0,
    source_val: float = 10.0,        # V_s for series circuits, I_s for parallel RLC
    i0: float = 0.0,                 # Initial inductor current i_L(0-) [A]
    v0: float = 0.0,                 # Initial capacitor voltage v_C(0-) [V]
    t_end_s: Optional[float] = None,
    n_points: int = 800,
    t_switch_s: Optional[float] = None,
    source_val_2: Optional[float] = None,
    r_ohm_2: Optional[float] = None,
) -> TransientResult:
    """Run exact analytical transient simulation for RL, RC, Series RLC, or Parallel RLC."""
    ctype = circuit_type.lower()
    exc = excitation.lower()

    if r_ohm <= 0 and ctype != "series_rlc":
        raise ValueError("Resistance R must be strictly positive (> 0 Ω).")
    if r_ohm < 0:
        raise ValueError("Resistance R cannot be negative.")
    if ctype in ("series_rl", "series_rlc", "parallel_rlc") and l_henry <= 0:
        raise ValueError("Inductance L must be strictly positive (> 0 H).")
    if ctype in ("series_rc", "series_rlc", "parallel_rlc") and c_farad <= 0:
        raise ValueError("Capacitance C must be strictly positive (> 0 F).")
    if ctype == "parallel_rlc" and r_ohm <= 0:
        raise ValueError("Parallel RLC requires R > 0 Ω.")

    vs1 = 0.0 if exc == "natural" else source_val
    is_switching = exc == "switching"

    # Estimate natural time scale if t_end_s is not given
    if ctype == "series_rl":
        tau_est = l_henry / r_ohm if r_ohm > 0 else 0.01
    elif ctype == "series_rc":
        tau_est = r_ohm * c_farad
    elif ctype == "series_rlc":
        alpha_est = r_ohm / (2.0 * l_henry)
        w0_est = 1.0 / math.sqrt(l_henry * c_farad)
        tau_est = (1.0 / alpha_est) if alpha_est > 1e-9 else (2.0 * math.pi / w0_est)
    elif ctype == "parallel_rlc":
        alpha_est = 1.0 / (2.0 * r_ohm * c_farad)
        w0_est = 1.0 / math.sqrt(l_henry * c_farad)
        tau_est = (1.0 / alpha_est) if alpha_est > 1e-9 else (2.0 * math.pi / w0_est)
    else:
        raise ValueError(f"Unsupported circuit_type: {circuit_type}")

    if t_end_s is None or t_end_s <= 0:
        t_end_s = max(6.0 * tau_est, 1e-6)

    if is_switching:
        if t_switch_s is None or t_switch_s <= 0 or t_switch_s >= t_end_s:
            t_switch_s = 0.4 * t_end_s
        vs2 = source_val_2 if source_val_2 is not None else 0.0
        r2 = r_ohm_2 if (r_ohm_2 is not None and r_ohm_2 > 0) else r_ohm
        n1 = max(50, int(n_points * (t_switch_s / t_end_s)))
        n2 = max(50, n_points - n1)
        t1 = np.linspace(0.0, t_switch_s, n1, endpoint=False)
        t2_local = np.linspace(0.0, t_end_s - t_switch_s, n2)
        t = np.concatenate([t1, t2_local + t_switch_s])
    else:
        t_switch_s = None
        vs2 = vs1
        r2 = r_ohm
        t = np.linspace(0.0, t_end_s, n_points)
        t1 = t
        t2_local = np.array([])

    steps: List[str] = []
    summary_rows: List[Tuple[str, str, str]] = []
    extra_currents: Dict[str, np.ndarray] = {}

    if ctype == "series_rl":
        tau1 = l_henry / r_ohm
        i1, vr1, vl1 = _solve_rl_segment(t1, r_ohm, l_henry, vs1, i0)
        if is_switching:
            # Continuity at t_sw: exact value at t_switch_s
            i_sw_arr, _, _ = _solve_rl_segment(np.array([t_switch_s]), r_ohm, l_henry, vs1, i0)
            i_sw = float(i_sw_arr[0])
            i2, vr2, vl2 = _solve_rl_segment(t2_local, r2, l_henry, vs2, i_sw)
            i_t = np.concatenate([i1, i2])
            v_r = np.concatenate([vr1, vr2])
            v_l = np.concatenate([vl1, vl2])
        else:
            i_t, v_r, v_l = i1, vr1, vl1

        i_ss = (vs2 / r2) if is_switching else (vs1 / r_ohm)
        peak_idx = int(np.argmax(np.abs(i_t)))
        peak_val = float(i_t[peak_idx])
        peak_time = float(t[peak_idx])
        settling_t = 4.0 * tau1  # ~98.2% settled (within 2%)

        steps = [
            f"SERIES RL TRANSIENT ANALYSIS ({exc.upper()} RESPONSE)",
            "=" * 64,
            "1. CIRCUIT PARAMETERS",
            f"   R = {format_eng(r_ohm, 'Ω')}   |   L = {format_eng(l_henry, 'H')}",
            f"   Time Constant  τ = L / R = {format_eng(tau1, 's')}",
            f"   Initial Inductor Current i(0⁻) = {format_eng(i0, 'A')}",
            f"   Stage 1 Source Vs₁ = {format_eng(vs1, 'V')}",
        ]
        if is_switching:
            tau2 = l_henry / r2
            steps += [
                f"   Switch Event at t_sw = {format_eng(t_switch_s, 's')}:",
                f"     Vs₂ = {format_eng(vs2, 'V')},  R₂ = {format_eng(r2, 'Ω')},  τ₂ = {format_eng(tau2, 's')}",
                f"     Continuity: i_L(t_sw⁺) = i_L(t_sw⁻) = {format_eng(i_sw, 'A')}",
            ]
        steps += [
            "",
            "2. ANALYTICAL EQUATIONS (Stage 1: 0 ≤ t" + (f" < {t_switch_s:.4g}s)" if is_switching else ")"),
            "   i(t)   = I_∞ + [i(0) − I_∞] · e^(−t/τ)",
            f"          = {vs1/r_ohm:.5g} + ({i0 - vs1/r_ohm:.5g}) · e^(−t / {tau1:.4g})  A",
            "   v_L(t) = L · di/dt = (Vs − R·i(0)) · e^(−t/τ)",
            "   v_R(t) = R · i(t)",
            "",
            "3. KEY RESPONSE METRICS",
            f"   Steady-state current I_∞  = {format_eng(i_ss, 'A')}",
            f"   2% Settling time (≈4τ)    = {format_eng(settling_t, 's')}",
            f"   Peak current              = {format_eng(peak_val, 'A')} at t = {format_eng(peak_time, 's')}",
            f"   Steady-state stored E_L   = {format_eng(0.5 * l_henry * i_ss * i_ss, 'J')}",
        ]
        summary_rows = [
            ("Circuit Type", "Series RL", exc.title()),
            ("R / L", format_eng(r_ohm, "Ω"), format_eng(l_henry, "H")),
            ("Time Constant τ = L/R", format_eng(tau1, "s"), f"4τ ≈ {format_eng(settling_t, 's')}"),
            ("Steady-State Current", format_eng(i_ss, "A"), ""),
            ("Peak Current", format_eng(peak_val, "A"), f"at {format_eng(peak_time, 's')}"),
        ]

        return TransientResult(
            circuit_type=ctype,
            excitation=exc,
            t=t,
            primary_v=v_l,
            primary_v_label="Inductor Voltage v_L(t) [V]",
            secondary_v=v_r,
            secondary_v_label="Resistor Voltage v_R(t) [V]",
            tertiary_v=None,
            tertiary_v_label="",
            current=i_t,
            current_label="Circuit Current i(t) [A]",
            tau_s=tau1,
            damping_regime="First-Order (RL)",
            roots_str=f"s = {-1.0/tau1:.4g} s⁻¹",
            peak_val=peak_val,
            peak_time_s=peak_time,
            overshoot_pct=0.0,
            settling_time_s=settling_t,
            t_switch_s=t_switch_s,
            steps_text="\n".join(steps),
            summary_rows=summary_rows,
        )

    if ctype == "series_rc":
        tau1 = r_ohm * c_farad
        i1, vc1, vr1 = _solve_rc_segment(t1, r_ohm, c_farad, vs1, v0)
        if is_switching:
            _, vc_sw_arr, _ = _solve_rc_segment(np.array([t_switch_s]), r_ohm, c_farad, vs1, v0)
            vc_sw = float(vc_sw_arr[0])
            i2, vc2, vr2 = _solve_rc_segment(t2_local, r2, c_farad, vs2, vc_sw)
            i_t = np.concatenate([i1, i2])
            v_c = np.concatenate([vc1, vc2])
            v_r = np.concatenate([vr1, vr2])
        else:
            i_t, v_c, v_r = i1, vc1, vr1

        v_ss = vs2 if is_switching else vs1
        peak_idx = int(np.argmax(np.abs(v_c)))
        peak_val = float(v_c[peak_idx])
        peak_time = float(t[peak_idx])
        settling_t = 4.0 * tau1

        steps = [
            f"SERIES RC TRANSIENT ANALYSIS ({exc.upper()} RESPONSE)",
            "=" * 64,
            "1. CIRCUIT PARAMETERS",
            f"   R = {format_eng(r_ohm, 'Ω')}   |   C = {format_eng(c_farad, 'F')}",
            f"   Time Constant  τ = R · C = {format_eng(tau1, 's')}",
            f"   Initial Capacitor Voltage v_C(0⁻) = {format_eng(v0, 'V')}",
            f"   Stage 1 Source Vs₁ = {format_eng(vs1, 'V')}",
        ]
        if is_switching:
            tau2 = r2 * c_farad
            steps += [
                f"   Switch Event at t_sw = {format_eng(t_switch_s, 's')}:",
                f"     Vs₂ = {format_eng(vs2, 'V')},  R₂ = {format_eng(r2, 'Ω')},  τ₂ = {format_eng(tau2, 's')}",
                f"     Continuity: v_C(t_sw⁺) = v_C(t_sw⁻) = {format_eng(vc_sw, 'V')}",
            ]
        steps += [
            "",
            "2. ANALYTICAL EQUATIONS (Stage 1)",
            "   v_C(t) = V_∞ + [v_C(0) − V_∞] · e^(−t/τ)",
            f"          = {vs1:.5g} + ({v0 - vs1:.5g}) · e^(−t / {tau1:.4g})  V",
            "   i(t)   = C · dv_C/dt = ((Vs − v_C(0))/R) · e^(−t/τ)",
            "   v_R(t) = R · i(t)",
            "",
            "3. KEY RESPONSE METRICS",
            f"   Steady-state v_C(∞)       = {format_eng(v_ss, 'V')}",
            f"   2% Settling time (≈4τ)    = {format_eng(settling_t, 's')}",
            f"   Peak capacitor voltage    = {format_eng(peak_val, 'V')} at t = {format_eng(peak_time, 's')}",
            f"   Steady-state stored E_C   = {format_eng(0.5 * c_farad * v_ss * v_ss, 'J')}",
        ]
        summary_rows = [
            ("Circuit Type", "Series RC", exc.title()),
            ("R / C", format_eng(r_ohm, "Ω"), format_eng(c_farad, "F")),
            ("Time Constant τ = RC", format_eng(tau1, "s"), f"4τ ≈ {format_eng(settling_t, 's')}"),
            ("Steady-State v_C", format_eng(v_ss, "V"), ""),
            ("Peak v_C", format_eng(peak_val, "V"), f"at {format_eng(peak_time, 's')}"),
        ]

        return TransientResult(
            circuit_type=ctype,
            excitation=exc,
            t=t,
            primary_v=v_c,
            primary_v_label="Capacitor Voltage v_C(t) [V]",
            secondary_v=v_r,
            secondary_v_label="Resistor Voltage v_R(t) [V]",
            tertiary_v=None,
            tertiary_v_label="",
            current=i_t,
            current_label="Circuit Current i(t) [A]",
            tau_s=tau1,
            damping_regime="First-Order (RC)",
            roots_str=f"s = {-1.0/tau1:.4g} s⁻¹",
            peak_val=peak_val,
            peak_time_s=peak_time,
            overshoot_pct=0.0,
            settling_time_s=settling_t,
            t_switch_s=t_switch_s,
            steps_text="\n".join(steps),
            summary_rows=summary_rows,
        )

    if ctype == "series_rlc":
        i1, vc1, vl1, vr1, meta1 = _solve_series_rlc_segment(
            t1, r_ohm, l_henry, c_farad, vs1, v0, i0
        )
        if is_switching:
            i_sw_a, vc_sw_a, _, _, _ = _solve_series_rlc_segment(
                np.array([t_switch_s]), r_ohm, l_henry, c_farad, vs1, v0, i0
            )
            i_sw = float(i_sw_a[0])
            vc_sw = float(vc_sw_a[0])
            i2, vc2, vl2, vr2, meta2 = _solve_series_rlc_segment(
                t2_local, r2, l_henry, c_farad, vs2, vc_sw, i_sw
            )
            i_t = np.concatenate([i1, i2])
            v_c = np.concatenate([vc1, vc2])
            v_l = np.concatenate([vl1, vl2])
            v_r = np.concatenate([vr1, vr2])
        else:
            i_t, v_c, v_l, v_r = i1, vc1, vl1, vr1
            meta2 = None

        alpha = meta1["alpha"]
        w0 = meta1["omega_0"]
        zeta = meta1["zeta"]
        wd = meta1["omega_d"]
        settling_t = (4.0 / alpha) if alpha > 1e-12 else None

        peak_idx = int(np.argmax(np.abs(v_c)))
        peak_val = float(v_c[peak_idx])
        peak_time = float(t[peak_idx])
        overshoot_pct = 0.0
        if exc == "step" and abs(vs1) > 1e-12 and zeta < 1.0:
            overshoot_pct = max(0.0, (peak_val - vs1) / abs(vs1) * 100.0)

        steps = [
            f"SERIES RLC SECOND-ORDER TRANSIENT ANALYSIS ({exc.upper()} RESPONSE)",
            "=" * 64,
            "1. CIRCUIT PARAMETERS",
            f"   R = {format_eng(r_ohm, 'Ω')}  |  L = {format_eng(l_henry, 'H')}  |  C = {format_eng(c_farad, 'F')}",
            f"   Initial Conditions: v_C(0⁻) = {format_eng(v0, 'V')},  i_L(0⁻) = {format_eng(i0, 'A')}",
            f"   Stage 1 Source Vs₁ = {format_eng(vs1, 'V')}",
            "",
            "2. CHARACTERISTIC PARAMETERS",
            f"   Neper frequency      α  = R / (2L)   = {alpha:.5g} Np/s",
            f"   Resonant frequency   ω₀ = 1 / √(LC)  = {w0:.5g} rad/s  (f₀ = {w0/(2*math.pi):.4g} Hz)",
            f"   Damping ratio        ζ  = α / ω₀     = {zeta:.5f}",
            f"   Damping regime       : {meta1['regime']}",
            f"   Characteristic roots : {meta1['roots_str']}",
        ]
        if wd is not None:
            steps.append(
                f"   Damped frequency     ωd = √(ω₀²−α²)  = {wd:.5g} rad/s  (fd = {wd/(2*math.pi):.4g} Hz)"
            )
        steps += [
            "",
            "3. CLOSED-FORM ANALYTICAL SOLUTION (Stage 1)",
            f"   {meta1['eq_str']}",
            "   i(t)   = C · dv_C/dt",
            "   v_R(t) = R · i(t),    v_L(t) = Vs − v_R(t) − v_C(t)",
        ]
        if is_switching and meta2 is not None:
            steps += [
                "",
                f"   Switch Event at t_sw = {format_eng(t_switch_s, 's')}: Vs₂ = {format_eng(vs2, 'V')}, R₂ = {format_eng(r2, 'Ω')}",
                f"   Continuity: v_C(t_sw) = {format_eng(vc_sw, 'V')},  i_L(t_sw) = {format_eng(i_sw, 'A')}",
                f"   Stage 2 Regime: {meta2['regime']}  |  {meta2['roots_str']}",
            ]
        steps += [
            "",
            "4. TRANSIENT PERFORMANCE METRICS",
            f"   Peak Capacitor Voltage = {format_eng(peak_val, 'V')} at t_p = {format_eng(peak_time, 's')}",
            f"   Percent Overshoot      = {overshoot_pct:.2f} %",
            f"   2% Settling Time (≈4/α)= {format_eng(settling_t, 's') if settling_t else '∞ (Undamped)'}",
        ]
        summary_rows = [
            ("Circuit Type", "Series RLC", meta1["regime"]),
            ("R / L / C", f"{format_eng(r_ohm, 'Ω')} / {format_eng(l_henry, 'H')}", format_eng(c_farad, "F")),
            ("α / ω₀ / ζ", f"α={alpha:.4g}, ω₀={w0:.4g}", f"ζ = {zeta:.4f}"),
            ("Roots", meta1["roots_str"], ""),
            ("Peak v_C", format_eng(peak_val, "V"), f"at {format_eng(peak_time, 's')}"),
            ("Overshoot", f"{overshoot_pct:.2f} %", f"t_s ≈ {format_eng(settling_t, 's') if settling_t else '∞'}"),
        ]

        return TransientResult(
            circuit_type=ctype,
            excitation=exc,
            t=t,
            primary_v=v_c,
            primary_v_label="Capacitor Voltage v_C(t) [V]",
            secondary_v=v_l,
            secondary_v_label="Inductor Voltage v_L(t) [V]",
            tertiary_v=v_r,
            tertiary_v_label="Resistor Voltage v_R(t) [V]",
            current=i_t,
            current_label="Series Current i(t) [A]",
            tau_s=(1.0 / alpha) if alpha > 1e-12 else None,
            alpha=alpha,
            omega_0=w0,
            omega_d=wd,
            zeta=zeta,
            damping_regime=meta1["regime"],
            roots_str=meta1["roots_str"],
            peak_val=peak_val,
            peak_time_s=peak_time,
            overshoot_pct=overshoot_pct,
            settling_time_s=settling_t,
            t_switch_s=t_switch_s,
            steps_text="\n".join(steps),
            summary_rows=summary_rows,
        )

    # Parallel RLC
    v1, il1, ir1, ic1, meta1 = _solve_parallel_rlc_segment(
        t1, r_ohm, l_henry, c_farad, vs1, v0, i0
    )
    if is_switching:
        v_sw_a, il_sw_a, _, _, _ = _solve_parallel_rlc_segment(
            np.array([t_switch_s]), r_ohm, l_henry, c_farad, vs1, v0, i0
        )
        v_sw = float(v_sw_a[0])
        il_sw = float(il_sw_a[0])
        v2, il2, ir2, ic2, meta2 = _solve_parallel_rlc_segment(
            t2_local, r2, l_henry, c_farad, vs2, v_sw, il_sw
        )
        v_node = np.concatenate([v1, v2])
        i_l = np.concatenate([il1, il2])
        i_r = np.concatenate([ir1, ir2])
        i_c = np.concatenate([ic1, ic2])
    else:
        v_node, i_l, i_r, i_c = v1, il1, ir1, ic1
        meta2 = None

    alpha = meta1["alpha"]
    w0 = meta1["omega_0"]
    zeta = meta1["zeta"]
    wd = meta1["omega_d"]
    settling_t = (4.0 / alpha) if alpha > 1e-12 else None
    peak_idx = int(np.argmax(np.abs(i_l)))
    peak_val = float(i_l[peak_idx])
    peak_time = float(t[peak_idx])
    overshoot_pct = 0.0
    if exc == "step" and abs(vs1) > 1e-12 and zeta < 1.0:
        overshoot_pct = max(0.0, (peak_val - vs1) / abs(vs1) * 100.0)

    steps = [
        f"PARALLEL RLC SECOND-ORDER TRANSIENT ANALYSIS ({exc.upper()} RESPONSE)",
        "=" * 64,
        "1. CIRCUIT PARAMETERS",
        f"   R = {format_eng(r_ohm, 'Ω')}  |  L = {format_eng(l_henry, 'H')}  |  C = {format_eng(c_farad, 'F')}",
        f"   Initial Conditions: v(0⁻) = {format_eng(v0, 'V')},  i_L(0⁻) = {format_eng(i0, 'A')}",
        f"   Stage 1 Current Source Is₁ = {format_eng(vs1, 'A')}",
        "",
        "2. CHARACTERISTIC PARAMETERS",
        f"   Neper frequency      α  = 1 / (2RC)  = {alpha:.5g} Np/s",
        f"   Resonant frequency   ω₀ = 1 / √(LC)  = {w0:.5g} rad/s  (f₀ = {w0/(2*math.pi):.4g} Hz)",
        f"   Damping ratio        ζ  = α / ω₀     = {zeta:.5f}",
        f"   Damping regime       : {meta1['regime']}",
        f"   Characteristic roots : {meta1['roots_str']}",
        "",
        "3. CLOSED-FORM ANALYTICAL SOLUTION (Stage 1)",
        f"   {meta1['eq_str']}",
        "   v(t) = L · di_L/dt,   i_R(t) = v(t)/R,   i_C(t) = I_s − i_R(t) − i_L(t)",
    ]
    if is_switching and meta2 is not None:
        steps += [
            "",
            f"   Switch Event at t_sw = {format_eng(t_switch_s, 's')}: Is₂ = {format_eng(vs2, 'A')}, R₂ = {format_eng(r2, 'Ω')}",
            f"   Continuity: v(t_sw) = {format_eng(v_sw, 'V')},  i_L(t_sw) = {format_eng(il_sw, 'A')}",
        ]
    steps += [
        "",
        "4. TRANSIENT PERFORMANCE METRICS",
        f"   Peak Inductor Current  = {format_eng(peak_val, 'A')} at t_p = {format_eng(peak_time, 's')}",
        f"   Percent Overshoot      = {overshoot_pct:.2f} %",
        f"   2% Settling Time (≈4/α)= {format_eng(settling_t, 's') if settling_t else '∞'}",
    ]

    summary_rows = [
        ("Circuit Type", "Parallel RLC", meta1["regime"]),
        ("R / L / C", f"{format_eng(r_ohm, 'Ω')} / {format_eng(l_henry, 'H')}", format_eng(c_farad, "F")),
        ("α / ω₀ / ζ", f"α={alpha:.4g}, ω₀={w0:.4g}", f"ζ = {zeta:.4f}"),
        ("Roots", meta1["roots_str"], ""),
        ("Peak i_L", format_eng(peak_val, "A"), f"at {format_eng(peak_time, 's')}"),
        ("Overshoot", f"{overshoot_pct:.2f} %", f"t_s ≈ {format_eng(settling_t, 's') if settling_t else '∞'}"),
    ]

    return TransientResult(
        circuit_type=ctype,
        excitation=exc,
        t=t,
        primary_v=v_node,
        primary_v_label="Node Voltage v(t) [V]",
        secondary_v=None,
        secondary_v_label="",
        tertiary_v=None,
        tertiary_v_label="",
        current=i_l,
        current_label="Inductor Current i_L(t) [A]",
        extra_currents={"i_R(t) [A]": i_r, "i_C(t) [A]": i_c},
        tau_s=(1.0 / alpha) if alpha > 1e-12 else None,
        alpha=alpha,
        omega_0=w0,
        omega_d=wd,
        zeta=zeta,
        damping_regime=meta1["regime"],
        roots_str=meta1["roots_str"],
        peak_val=peak_val,
        peak_time_s=peak_time,
        overshoot_pct=overshoot_pct,
        settling_time_s=settling_t,
        t_switch_s=t_switch_s,
        steps_text="\n".join(steps),
        summary_rows=summary_rows,
    )
