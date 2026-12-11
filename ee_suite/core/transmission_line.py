"""Transmission Line Simulator Engine (Receiving End -> Sending End).

Key Capabilities:
  - Full 3-phase positive-sequence per-phase receiving-to-sending solver
  - Supported Models:
      1. Short Line (< 80 km)
      2. Medium Line — Nominal-π
      3. Medium Line — Nominal-T
      4. Long Line — Exact Distributed Parameter (Hyperbolic cosh/sinh)
      5. Long Line — Approximate Distributed (2-term Series / Equivalent-π)
  - Full ABCD parameter matrices with reciprocity check (AD - BC)
  - Surge Impedance Zc & Surge Impedance Loading (SIL) + loading ratio
  - Voltage Regulation (VR%) with Ferranti Effect detection
  - Optional Sending-End and/or Receiving-End Termination Networks:
      * None
      * Power Transformer (turns ratio, vector group Y-Y/Δ-Y/Y-Δ/Δ-Δ, series Z_tx)
      * Delta / Wye Network (Series Z, Shunt Y compensation, or Δ->Y converted impedance)
    combined via exact ABCD matrix cascading: M_total = M_send @ M_line @ M_recv
  - Spatial voltage |V(x)|, current |I(x)|, phase angle δ(x), and power flow profiles along x ∈ [0, l]
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from .complex_math import format_both, format_num, format_polar, format_rect, from_polar, to_polar
from .units import format_eng


@dataclass
class ABCDMatrix:
    """2x2 complex ABCD two-port parameter matrix."""

    A: complex
    B: complex
    C: complex
    D: complex

    def cascade(self, other: "ABCDMatrix") -> "ABCDMatrix":
        """Matrix product self @ other (cascading left-to-right from Sending to Receiving)."""
        return ABCDMatrix(
            A=self.A * other.A + self.B * other.C,
            B=self.A * other.B + self.B * other.D,
            C=self.C * other.A + self.D * other.C,
            D=self.C * other.B + self.D * other.D,
        )

    def apply(self, v_out: complex, i_out: complex) -> Tuple[complex, complex]:
        """Compute input (V_in, I_in) from output (V_out, I_out)."""
        return (
            self.A * v_out + self.B * i_out,
            self.C * v_out + self.D * i_out,
        )

    @property
    def det(self) -> complex:
        return self.A * self.D - self.B * self.C


@dataclass
class EndNetworkConfig:
    """Configuration for an optional network at Sending End or Receiving End."""

    kind: str = "none"                  # "none", "transformer", "dw_series", "dw_shunt"
    label: str = "Direct Connection"
    # Transformer parameters
    v_primary_kv: float = 13.8          # Source-side (sending) or Line-side (receiving) kV LL
    v_secondary_kv: float = 230.0       # Line-side (sending) or Load-side (receiving) kV LL
    vector_group: str = "Y-Y"           # "Y-Y", "Δ-Y", "Y-Δ", "Δ-Δ"
    phase_shift_deg: float = 0.0        # e.g., 0°, +30°, -30°
    z_tx_ohm_line_side: complex = 0j    # Equivalent series impedance referred to line side [Ω/ph]
    # Delta/Wye network impedance (always specified in Ω; if connection == 'delta', converted to Y = Z/3)
    dw_connection: str = "wye"          # "wye" or "delta"
    dw_z_ohm: complex = 0j              # Per-branch impedance [Ω]


@dataclass
class BusState:
    """Electrical quantities at a 3-phase bus."""

    name: str
    v_ph: complex                       # Phase (L-N) voltage [V]
    i_line: complex                     # Line current [A]

    @property
    def v_ll_mag(self) -> float:
        return abs(self.v_ph) * math.sqrt(3.0)

    @property
    def v_ph_mag(self) -> float:
        return abs(self.v_ph)

    @property
    def v_angle_deg(self) -> float:
        return to_polar(self.v_ph)[1]

    @property
    def i_mag(self) -> float:
        return abs(self.i_line)

    @property
    def i_angle_deg(self) -> float:
        return to_polar(self.i_line)[1]

    @property
    def s_3ph(self) -> complex:
        """Total 3-phase complex power S = 3 * V_ph * I_line*  [VA]."""
        return 3.0 * self.v_ph * self.i_line.conjugate()

    @property
    def p_3ph_w(self) -> float:
        return self.s_3ph.real

    @property
    def q_3ph_var(self) -> float:
        return self.s_3ph.imag

    @property
    def s_3ph_va(self) -> float:
        return abs(self.s_3ph)

    @property
    def pf(self) -> float:
        s = self.s_3ph_va
        return abs(self.p_3ph_w / s) if s > 1e-12 else 1.0

    @property
    def pf_type(self) -> str:
        s = self.s_3ph_va
        if s < 1e-12 or abs(self.q_3ph_var) < 1e-9 * s:
            return "Unity"
        return "Lagging" if self.q_3ph_var > 0 else "Leading"


@dataclass
class TransmissionLineResult:
    """Comprehensive Transmission Line simulation output."""

    model: str                          # "short", "medium_pi", "medium_t", "long_exact", "long_approx"
    model_display: str
    length_km: float
    frequency_hz: float

    # Line parameters
    z_per_km: complex                   # r + j*w*L  [Ω/km]
    y_per_km: complex                   # g + j*w*C  [S/km]
    z_total: complex                    # Z = z * l  [Ω]
    y_total: complex                    # Y = y * l  [S]
    gamma: complex                      # α + jβ     [1/km]
    zc: complex                         # Characteristic / surge impedance [Ω]
    zc_lossless: float                  # sqrt(L/C)  [Ω]
    wavelength_km: float
    electrical_length_deg: float

    # ABCD matrices
    abcd_line: ABCDMatrix
    abcd_send: ABCDMatrix
    abcd_recv: ABCDMatrix
    abcd_total: ABCDMatrix

    # End configs
    send_net: EndNetworkConfig
    recv_net: EndNetworkConfig

    # Bus states (from Load -> Line Recv -> Line Send -> Source)
    bus_load: BusState
    bus_line_recv: BusState
    bus_line_send: BusState
    bus_source: BusState

    # Performance metrics (bare line & overall system)
    vr_line_pct: float                  # Bare transmission line VR%
    vr_total_pct: float                 # Overall Source-to-Load VR%
    v_nl_line_ll_kv: float              # No-load receiving voltage on bare line [kV]
    efficiency_line_pct: float
    efficiency_total_pct: float
    p_loss_line_w: float
    q_loss_line_var: float
    p_loss_total_w: float
    q_loss_total_var: float
    power_angle_deg: float              # δ = ∠Vs_line - ∠Vr_line
    sil_mw: float                       # Surge Impedance Loading at line rated Vr [MW]
    sil_ratio: float                    # Pr / SIL
    ferranti_detected: bool

    # Spatial profiles along the bare transmission line (x=0 Sending -> x=l Receiving)
    x_km: np.ndarray
    v_profile_kv: np.ndarray            # Line-to-line voltage magnitude |V_LL(x)| [kV]
    v_profile_pu: np.ndarray            # Per-unit voltage |V(x)| / |V_R|
    i_profile_a: np.ndarray             # Line current magnitude |I(x)| [A]
    angle_profile_deg: np.ndarray       # Voltage phase angle ∠V(x) [deg]
    p_profile_mw: np.ndarray            # 3-phase active power P(x) [MW]

    steps_text: str = ""
    summary_rows: List[Tuple[str, str, str]] = field(default_factory=list)


# Realistic textbook transmission line presets
LINE_PRESETS: Dict[str, dict] = {
    "69 kV Short Line (40 km)": {
        "model": "short",
        "length_km": 40.0,
        "freq_hz": 60.0,
        "r_ohm_km": 0.18,
        "l_mh_km": 1.15,
        "c_uf_km": 0.0098,
        "g_us_km": 0.0,
        "vr_ll_kv": 69.0,
        "pr_mw": 25.0,
        "pf_r": 0.85,
        "pf_type": "Lagging",
    },
    "138 kV Medium Line - Nominal π (150 km)": {
        "model": "medium_pi",
        "length_km": 150.0,
        "freq_hz": 60.0,
        "r_ohm_km": 0.095,
        "l_mh_km": 1.25,
        "c_uf_km": 0.0094,
        "g_us_km": 0.0,
        "vr_ll_kv": 138.0,
        "pr_mw": 80.0,
        "pf_r": 0.90,
        "pf_type": "Lagging",
    },
    "230 kV Long Line - Exact Distributed (320 km)": {
        "model": "long_exact",
        "length_km": 320.0,
        "freq_hz": 60.0,
        "r_ohm_km": 0.055,
        "l_mh_km": 1.05,
        "c_uf_km": 0.0112,
        "g_us_km": 0.0,
        "vr_ll_kv": 230.0,
        "pr_mw": 180.0,
        "pf_r": 0.92,
        "pf_type": "Lagging",
    },
    "500 kV EHV Line - Light Load / Ferranti Demo (400 km)": {
        "model": "long_exact",
        "length_km": 400.0,
        "freq_hz": 60.0,
        "r_ohm_km": 0.028,
        "l_mh_km": 0.88,
        "c_uf_km": 0.0132,
        "g_us_km": 0.0,
        "vr_ll_kv": 500.0,
        "pr_mw": 150.0,
        "pf_r": 0.98,
        "pf_type": "Lagging",
    },
}


def build_end_network_abcd(cfg: EndNetworkConfig, is_sending_end: bool) -> ABCDMatrix:
    """Construct the exact 2x2 ABCD matrix for a Sending-End or Receiving-End network.

    Conventions (input = left/sending side, output = right/receiving side):
      - None: Identity [1, 0; 0, 1]
      - Transformer:
          Complex ratio a = (V_left / V_right) * exp(j * shift_rad)
          With series impedance Z_tx referred to the LINE side:
            * At Sending End (left = source, right = line):
                V_left  = a * (V_line + Z_tx * I_line) = a * V_line + (a * Z_tx) * I_line
                I_left  = I_line / a*
            * At Receiving End (left = line, right = load):
                V_line  = a * V_load + Z_tx * (I_load / a*)
                I_line  = I_load / a*
          Notice exact complex power balance in both cases!
      - Delta/Wye Series Impedance:
          If Delta-connected, per-phase Y equivalent is Z_ph = Z_delta / 3.
          ABCD = [1, Z_ph; 0, 1]
      - Delta/Wye Shunt Branch (e.g., Shunt Reactor or Capacitor Bank):
          If Delta-connected, per-phase Y equivalent is Z_ph = Z_delta / 3 => Y_ph = 3 / Z_delta.
          ABCD = [1, 0; Y_ph, 1]
    """
    kind = cfg.kind.lower()
    if kind == "none":
        return ABCDMatrix(1 + 0j, 0j, 0j, 1 + 0j)

    if kind == "transformer":
        if cfg.v_primary_kv <= 0 or cfg.v_secondary_kv <= 0:
            raise ValueError("Transformer rated voltages V1 and V2 must be positive.")
        # Left side is primary, right side is secondary
        n = cfg.v_primary_kv / cfg.v_secondary_kv
        a = from_polar(n, cfg.phase_shift_deg)
        a_conj = a.conjugate()
        z_tx = cfg.z_tx_ohm_line_side
        if is_sending_end:
            return ABCDMatrix(A=a, B=a * z_tx, C=0j, D=1.0 / a_conj)
        else:
            return ABCDMatrix(A=a, B=z_tx / a_conj, C=0j, D=1.0 / a_conj)

    # Delta/Wye impedance network
    z_ph = cfg.dw_z_ohm / 3.0 if cfg.dw_connection.lower() == "delta" else cfg.dw_z_ohm
    if kind == "dw_series":
        return ABCDMatrix(A=1 + 0j, B=z_ph, C=0j, D=1 + 0j)
    if kind == "dw_shunt":
        if abs(z_ph) < 1e-15:
            raise ZeroDivisionError("Shunt Delta/Wye branch impedance cannot be zero (dead short).")
        y_ph = 1.0 / z_ph
        return ABCDMatrix(A=1 + 0j, B=0j, C=y_ph, D=1 + 0j)

    raise ValueError(f"Unknown end network kind: {cfg.kind}")


def compute_line_abcd(
    model: str, z_total: complex, y_total: complex, gamma: complex, zc: complex, length_km: float
) -> Tuple[ABCDMatrix, str]:
    """Compute ABCD parameters for the chosen transmission line model."""
    m = model.lower()
    yz = y_total * z_total

    if m == "short":
        return ABCDMatrix(1 + 0j, z_total, 0j, 1 + 0j), "Short Line Model"

    if m == "medium_pi":
        a = 1.0 + 0.5 * yz
        b = z_total
        c = y_total * (1.0 + 0.25 * yz)
        return ABCDMatrix(a, b, c, a), "Medium Line — Nominal-π Model"

    if m == "medium_t":
        a = 1.0 + 0.5 * yz
        b = z_total * (1.0 + 0.25 * yz)
        c = y_total
        return ABCDMatrix(a, b, c, a), "Medium Line — Nominal-T Model"

    if m == "long_exact":
        if abs(y_total) < 1e-15 or abs(z_total) < 1e-15:
            # Degenerate lossless/zero-shunt fallback
            return ABCDMatrix(1 + 0j, z_total, y_total, 1 + 0j), "Long Line — Exact Distributed"
        gl = gamma * length_km
        a = cmath.cosh(gl)
        b = zc * cmath.sinh(gl)
        c = cmath.sinh(gl) / zc
        return ABCDMatrix(a, b, c, a), "Long Line — Exact Distributed (Hyperbolic)"

    if m == "long_approx":
        # 2-term Taylor / approximate distributed series expansion
        a = 1.0 + yz / 2.0 + (yz * yz) / 24.0
        b = z_total * (1.0 + yz / 6.0)
        c = y_total * (1.0 + yz / 6.0)
        return ABCDMatrix(a, b, c, a), "Long Line — Approximate Distributed (Series)"

    raise ValueError(f"Unsupported transmission line model: {model}")


def simulate_transmission_line(
    length_km: float,
    frequency_hz: float,
    r_ohm_km: float,
    l_mh_km: float,
    c_uf_km: float,
    g_us_km: float = 0.0,
    model: str = "long_exact",
    # Receiving-end load specification (at Load Bus)
    vr_ll_v: float = 230_000.0,
    load_mode: str = "power_pf",         # "power_pf", "apparent_pf", "impedance"
    pr_3ph_w: float = 180e6,
    sr_3ph_va: float = 200e6,
    pf_r: float = 0.92,
    pf_type: str = "Lagging",            # "Lagging", "Leading", "Unity"
    z_load_ohm: complex = 250 + 100j,
    z_load_connection: str = "wye",      # "wye" or "delta"
    # Optional end networks
    send_net: Optional[EndNetworkConfig] = None,
    recv_net: Optional[EndNetworkConfig] = None,
    n_profile_points: int = 200,
) -> TransmissionLineResult:
    """Solve transmission line from Receiving End -> Sending End."""
    if length_km <= 0:
        raise ValueError("Line length must be strictly positive (> 0 km).")
    if frequency_hz <= 0:
        raise ValueError("System frequency must be strictly positive (> 0 Hz).")
    if vr_ll_v <= 0:
        raise ValueError("Receiving-end line-to-line voltage must be strictly positive.")
    if r_ohm_km < 0 or l_mh_km < 0 or c_uf_km < 0 or g_us_km < 0:
        raise ValueError("Line parameters r, L, C, g cannot be negative.")

    send_net = send_net or EndNetworkConfig()
    recv_net = recv_net or EndNetworkConfig()

    omega = 2.0 * math.pi * frequency_hz
    l_h_km = l_mh_km * 1e-3
    c_f_km = c_uf_km * 1e-6
    g_s_km = g_us_km * 1e-6

    z_per_km = complex(r_ohm_km, omega * l_h_km)
    y_per_km = complex(g_s_km, omega * c_f_km)
    z_total = z_per_km * length_km
    y_total = y_per_km * length_km

    # Propagation constant & characteristic impedance
    if abs(y_per_km) > 1e-18 and abs(z_per_km) > 1e-18:
        gamma = cmath.sqrt(z_per_km * y_per_km)
        if gamma.real < 0:
            gamma = -gamma
        zc = cmath.sqrt(z_per_km / y_per_km)
        zc_lossless = math.sqrt(l_h_km / c_f_km) if (l_h_km > 0 and c_f_km > 0) else abs(zc)
        beta = gamma.imag
        wavelength_km = (2.0 * math.pi / beta) if beta > 1e-12 else float("inf")
        elec_len_deg = math.degrees(beta * length_km)
    else:
        gamma = 0j
        zc = complex(float("inf"), 0.0)
        zc_lossless = float("inf")
        wavelength_km = float("inf")
        elec_len_deg = 0.0

    # 1. Receiving-End (Load Bus) Voltage & Current phasors (V_R taken as 0° reference)
    v_load_ph = complex(vr_ll_v / math.sqrt(3.0), 0.0)

    lm = load_mode.lower()
    if lm in ("power_pf", "apparent_pf"):
        if not (0.0 < pf_r <= 1.0):
            raise ValueError("Receiving-end power factor must be in (0, 1].")
        phi = math.acos(pf_r)
        pft = pf_type.lower()
        if pft == "leading":
            phi = -phi
        elif pft == "unity":
            phi = 0.0
            pf_r = 1.0

        if lm == "power_pf":
            if pr_3ph_w < 0:
                raise ValueError("Receiving-end active power P_R cannot be negative.")
            s_mag = pr_3ph_w / pf_r
        else:
            if sr_3ph_va < 0:
                raise ValueError("Receiving-end apparent power S_R cannot be negative.")
            s_mag = sr_3ph_va

        i_mag = s_mag / (math.sqrt(3.0) * vr_ll_v)
        # Lagging load -> current lags voltage by phi => angle = -phi
        i_load = from_polar(i_mag, -math.degrees(phi))
    elif lm == "impedance":
        z_ph_load = z_load_ohm / 3.0 if z_load_connection.lower() == "delta" else z_load_ohm
        if abs(z_ph_load) < 1e-15:
            raise ZeroDivisionError("Receiving-end load impedance cannot be zero.")
        i_load = v_load_ph / z_ph_load
    else:
        raise ValueError(f"Unsupported load_mode: {load_mode}")

    bus_load = BusState("Load Bus (Receiving End)", v_load_ph, i_load)

    # 2. Build ABCD matrices & cascade Receiving -> Sending
    abcd_recv = build_end_network_abcd(recv_net, is_sending_end=False)
    abcd_line, model_display = compute_line_abcd(model, z_total, y_total, gamma, zc, length_km)
    abcd_send = build_end_network_abcd(send_net, is_sending_end=True)
    abcd_total = abcd_send.cascade(abcd_line).cascade(abcd_recv)

    # Step backward bus-by-bus
    v_line_r, i_line_r = abcd_recv.apply(v_load_ph, i_load)
    bus_line_recv = BusState("Line Receiving End", v_line_r, i_line_r)

    v_line_s, i_line_s = abcd_line.apply(v_line_r, i_line_r)
    bus_line_send = BusState("Line Sending End", v_line_s, i_line_s)

    v_src, i_src = abcd_send.apply(v_line_s, i_line_s)
    bus_source = BusState("Sending Source Bus", v_src, i_src)

    # 3. Voltage Regulation, Efficiency, Losses, SIL
    v_nl_line_ph = abs(v_line_s) / abs(abcd_line.A) if abs(abcd_line.A) > 1e-15 else abs(v_line_s)
    v_nl_line_ll_kv = (v_nl_line_ph * math.sqrt(3.0)) / 1e3
    vr_line_pct = (
        (v_nl_line_ph - abs(v_line_r)) / abs(v_line_r) * 100.0
        if abs(v_line_r) > 1e-15
        else 0.0
    )

    v_nl_total_ph = abs(v_src) / abs(abcd_total.A) if abs(abcd_total.A) > 1e-15 else abs(v_src)
    vr_total_pct = (
        (v_nl_total_ph - abs(v_load_ph)) / abs(v_load_ph) * 100.0
        if abs(v_load_ph) > 1e-15
        else 0.0
    )

    p_loss_line = bus_line_send.p_3ph_w - bus_line_recv.p_3ph_w
    q_loss_line = bus_line_send.q_3ph_var - bus_line_recv.q_3ph_var
    p_loss_total = bus_source.p_3ph_w - bus_load.p_3ph_w
    q_loss_total = bus_source.q_3ph_var - bus_load.q_3ph_var

    eff_line = (
        (bus_line_recv.p_3ph_w / bus_line_send.p_3ph_w) * 100.0
        if bus_line_send.p_3ph_w > 1e-9
        else 0.0
    )
    eff_total = (
        (bus_load.p_3ph_w / bus_source.p_3ph_w) * 100.0
        if bus_source.p_3ph_w > 1e-9
        else 0.0
    )

    power_angle_deg = bus_line_send.v_angle_deg - bus_line_recv.v_angle_deg

    # SIL based on line receiving-end nominal L-L voltage (in kV -> MW)
    v_line_r_kv = bus_line_recv.v_ll_mag / 1e3
    if math.isfinite(abs(zc)) and abs(zc) > 1e-12:
        sil_mw = (v_line_r_kv * v_line_r_kv) / abs(zc)
        sil_ratio = (bus_line_recv.p_3ph_w / 1e6) / sil_mw if sil_mw > 1e-12 else 0.0
    else:
        sil_mw = 0.0
        sil_ratio = 0.0

    ferranti_detected = (vr_line_pct < 0.0) or (bus_line_recv.v_ll_mag > bus_line_send.v_ll_mag)

    # 4. Compute Spatial Voltage & Current Profile along line x ∈ [0, length_km]
    #    x = 0 is Sending End, x = length_km is Receiving End (d = length_km - x)
    x_km = np.linspace(0.0, length_km, n_profile_points)
    d_km = length_km - x_km
    v_x = np.zeros(n_profile_points, dtype=np.complex128)
    i_x = np.zeros(n_profile_points, dtype=np.complex128)

    m_low = model.lower()
    if m_low == "short" or abs(y_per_km) < 1e-18:
        v_x = v_line_r + i_line_r * z_per_km * d_km
        i_x = np.full(n_profile_points, i_line_r, dtype=np.complex128)
    elif m_low == "medium_pi":
        # Shunt Y/2 lumped at both ends, series impedance along interior
        i_series = i_line_r + 0.5 * y_total * v_line_r
        v_x = v_line_r + i_series * z_per_km * d_km
        i_x = np.full(n_profile_points, i_series, dtype=np.complex128)
        i_x[0] = i_line_s
        i_x[-1] = i_line_r
    elif m_low == "medium_t":
        # Series Z/2 on each half, lumped shunt Y at midpoint x = l/2
        v_mid = v_line_r + 0.5 * z_total * i_line_r
        for k, xk in enumerate(x_km):
            if xk >= 0.5 * length_km:
                v_x[k] = v_line_r + z_per_km * (length_km - xk) * i_line_r
                i_x[k] = i_line_r
            else:
                v_x[k] = v_mid + z_per_km * (0.5 * length_km - xk) * i_line_s
                i_x[k] = i_line_s
    else:
        # Distributed hyperbolic profile (exact for long_exact, and physically consistent for long_approx)
        gd = gamma * d_km
        cosh_gd = np.cosh(gd)
        sinh_gd = np.sinh(gd)
        v_x = v_line_r * cosh_gd + i_line_r * zc * sinh_gd
        i_x = i_line_r * cosh_gd + (v_line_r / zc) * sinh_gd

    v_profile_kv = (np.abs(v_x) * math.sqrt(3.0)) / 1e3
    v_profile_pu = np.abs(v_x) / abs(v_line_r) if abs(v_line_r) > 1e-15 else np.ones_like(x_km)
    i_profile_a = np.abs(i_x)
    angle_profile_deg = np.degrees(np.angle(v_x))
    p_profile_mw = (3.0 * np.real(v_x * np.conj(i_x))) / 1e6

    # 5. Build detailed step-by-step engineering report
    has_end_nets = (send_net.kind != "none") or (recv_net.kind != "none")
    lines = [
        f"TRANSMISSION LINE SIMULATION — {model_display.upper()}",
        "=" * 70,
        "1. LINE CONSTANTS & PROPAGATION PARAMETERS",
        f"   Length l = {length_km:.2f} km  |  Frequency f = {frequency_hz:g} Hz  (ω = {omega:.2f} rad/s)",
        f"   r = {r_ohm_km:.5g} Ω/km  |  L = {l_mh_km:.5g} mH/km (xL = {omega*l_h_km:.5g} Ω/km)",
        f"   g = {g_us_km:.5g} µS/km  |  C = {c_uf_km:.5g} µF/km (bC = {omega*c_f_km*1e6:.5g} µS/km)",
        f"   Series Impedance  Z = z·l = {format_both(z_total, 4, 'Ω')}",
        f"   Shunt Admittance  Y = y·l = {format_both(y_total * 1e6, 4, 'µS')}",
    ]
    if math.isfinite(abs(zc)):
        lines += [
            f"   Propagation Const γ = α + jβ = {gamma.real:.6e} + j{gamma.imag:.6e} km⁻¹",
            f"   Wavelength λ = {wavelength_km:.1f} km   |   Electrical Length βl = {elec_len_deg:.2f}°",
            f"   Surge Impedance   Zc = {format_both(zc, 3, 'Ω')}  (Lossless √(L/C) = {zc_lossless:.2f} Ω)",
            f"   Surge Imp. Loading SIL = V_R²/|Zc| = {sil_mw:.2f} MW   (Load/SIL = {sil_ratio:.2f}×)",
        ]

    lines += [
        "",
        "2. BARE LINE ABCD PARAMETERS",
        f"   A = {format_both(abcd_line.A, 5)}",
        f"   B = {format_both(abcd_line.B, 4, 'Ω')}",
        f"   C = {format_both(abcd_line.C * 1e6, 4, 'µS')}",
        f"   D = {format_both(abcd_line.D, 5)}",
        f"   Reciprocity Check (AD − BC) = {format_rect(abcd_line.det, 6)}",
    ]

    if has_end_nets:
        lines += [
            "",
            "3. CASCADED SYSTEM ABCD PARAMETERS (M_tot = M_send · M_line · M_recv)",
            f"   Sending-End Network   : {send_net.label}",
            f"   Receiving-End Network : {recv_net.label}",
            f"   A_tot = {format_both(abcd_total.A, 5)}",
            f"   B_tot = {format_both(abcd_total.B, 4, 'Ω')}",
            f"   C_tot = {format_both(abcd_total.C * 1e6, 4, 'µS')}",
            f"   D_tot = {format_both(abcd_total.D, 5)}",
            f"   det(M_tot) = {format_rect(abcd_total.det, 6)}",
        ]

    sec_num = 4 if has_end_nets else 3
    lines += [
        "",
        f"{sec_num}. RECEIVING-END TO SENDING-END SOLUTION (BUS-BY-BUS)",
        f"   [Load Bus (Receiving)]",
        f"     V_LL = {bus_load.v_ll_mag/1e3:.4f} kV  (V_ph = {format_polar(bus_load.v_ph/1e3, 4, 'kV')})",
        f"     I_L  = {format_polar(bus_load.i_line, 3, 'A')}",
        f"     S_R  = {bus_load.p_3ph_w/1e6:.4f} MW + j{bus_load.q_3ph_var/1e6:.4f} Mvar  (|S|={bus_load.s_3ph_va/1e6:.4f} MVA, PF={bus_load.pf:.4f} {bus_load.pf_type})",
    ]
    if recv_net.kind != "none":
        lines += [
            f"   [Line Receiving End (After {recv_net.label})]",
            f"     V_LL = {bus_line_recv.v_ll_mag/1e3:.4f} kV  (V_ph = {format_polar(bus_line_recv.v_ph/1e3, 4, 'kV')})",
            f"     I_R  = {format_polar(bus_line_recv.i_line, 3, 'A')}",
            f"     S_LR = {bus_line_recv.p_3ph_w/1e6:.4f} MW + j{bus_line_recv.q_3ph_var/1e6:.4f} Mvar  (PF={bus_line_recv.pf:.4f} {bus_line_recv.pf_type})",
        ]

    lines += [
        f"   [Line Sending End]",
        f"     V_S,ph = A·V_R + B·I_R = {format_polar(bus_line_send.v_ph/1e3, 4, 'kV')}",
        f"     V_S,LL = √3·|V_S,ph|   = {bus_line_send.v_ll_mag/1e3:.4f} kV  (δ = {power_angle_deg:.2f}°)",
        f"     I_S    = C·V_R + D·I_R = {format_polar(bus_line_send.i_line, 3, 'A')}",
        f"     S_S    = {bus_line_send.p_3ph_w/1e6:.4f} MW + j{bus_line_send.q_3ph_var/1e6:.4f} Mvar  (|S|={bus_line_send.s_3ph_va/1e6:.4f} MVA, PF={bus_line_send.pf:.4f} {bus_line_send.pf_type})",
    ]

    if send_net.kind != "none":
        lines += [
            f"   [Sending Source Bus (Before {send_net.label})]",
            f"     V_LL = {bus_source.v_ll_mag/1e3:.4f} kV  (V_ph = {format_polar(bus_source.v_ph/1e3, 4, 'kV')})",
            f"     I_src= {format_polar(bus_source.i_line, 3, 'A')}",
            f"     S_src= {bus_source.p_3ph_w/1e6:.4f} MW + j{bus_source.q_3ph_var/1e6:.4f} Mvar  (PF={bus_source.pf:.4f} {bus_source.pf_type})",
        ]

    lines += [
        "",
        f"{sec_num + 1}. PERFORMANCE, REGULATION & LOSSES",
        f"   No-Load Receiving Voltage |V_S|/|A| = {v_nl_line_ll_kv:.4f} kV (LL)",
        f"   Line Voltage Regulation   VR%       = {vr_line_pct:+.3f} %"
        + ("   [FERRANTI EFFECT: Vr > Vs / Negative VR]" if ferranti_detected else ""),
        f"   Line Active Power Loss    P_loss    = {format_eng(p_loss_line, 'W')}",
        f"   Line Reactive Power Loss  Q_loss    = {format_eng(q_loss_line, 'var')}",
        f"   Line Efficiency           η_line    = {eff_line:.3f} %",
    ]
    if has_end_nets:
        lines += [
            f"   End-to-End Regulation     VR_tot%   = {vr_total_pct:+.3f} %",
            f"   End-to-End Efficiency     η_tot     = {eff_total:.3f} %",
            f"   Total System Loss         P_loss    = {format_eng(p_loss_total, 'W')}",
        ]

    summary_rows = [
        ("Line Model", model_display, f"{length_km:.1f} km @ {frequency_hz:g} Hz"),
        ("Receiving Voltage V_R (LL)", f"{bus_load.v_ll_mag/1e3:.4f} kV", f"∠ {bus_load.v_angle_deg:.2f}°"),
        ("Receiving Current I_R", f"{bus_load.i_mag:.3f} A", f"∠ {bus_load.i_angle_deg:.2f}°"),
        ("Receiving Power S_R", f"{bus_load.p_3ph_w/1e6:.3f} MW + j{bus_load.q_3ph_var/1e6:.3f} Mvar", f"PF {bus_load.pf:.4f} {bus_load.pf_type}"),
        ("Line Sending Voltage V_S (LL)", f"{bus_line_send.v_ll_mag/1e3:.4f} kV", f"∠ {bus_line_send.v_angle_deg:.2f}°"),
        ("Line Sending Current I_S", f"{bus_line_send.i_mag:.3f} A", f"∠ {bus_line_send.i_angle_deg:.2f}°"),
        ("Line Sending Power S_S", f"{bus_line_send.p_3ph_w/1e6:.3f} MW + j{bus_line_send.q_3ph_var/1e6:.3f} Mvar", f"PF {bus_line_send.pf:.4f} {bus_line_send.pf_type}"),
        ("Voltage Regulation (Line)", f"{vr_line_pct:+.3f} %", "Ferranti Effect" if ferranti_detected else "Normal Drop"),
        ("Transmission Efficiency", f"{eff_line:.3f} %", f"Loss: {format_eng(p_loss_line, 'W')}"),
        ("Surge Impedance Zc / SIL", f"{abs(zc):.2f} Ω" if math.isfinite(abs(zc)) else "N/A", f"{sil_mw:.2f} MW ({sil_ratio:.2f}× SIL)"),
        ("ABCD: A (= D)", format_rect(abcd_line.A, 5), format_polar(abcd_line.A, 5)),
        ("ABCD: B (Ω)", format_rect(abcd_line.B, 4), format_polar(abcd_line.B, 4)),
        ("ABCD: C (µS)", format_rect(abcd_line.C * 1e6, 4), format_polar(abcd_line.C * 1e6, 4)),
    ]
    if has_end_nets:
        summary_rows += [
            ("Source Bus V_src (LL)", f"{bus_source.v_ll_mag/1e3:.4f} kV", f"∠ {bus_source.v_angle_deg:.2f}°"),
            ("Source Bus I_src", f"{bus_source.i_mag:.3f} A", f"∠ {bus_source.i_angle_deg:.2f}°"),
            ("End-to-End VR% / η%", f"{vr_total_pct:+.3f} %", f"{eff_total:.3f} %"),
        ]

    return TransmissionLineResult(
        model=model,
        model_display=model_display,
        length_km=length_km,
        frequency_hz=frequency_hz,
        z_per_km=z_per_km,
        y_per_km=y_per_km,
        z_total=z_total,
        y_total=y_total,
        gamma=gamma,
        zc=zc,
        zc_lossless=zc_lossless,
        wavelength_km=wavelength_km,
        electrical_length_deg=elec_len_deg,
        abcd_line=abcd_line,
        abcd_send=abcd_send,
        abcd_recv=abcd_recv,
        abcd_total=abcd_total,
        send_net=send_net,
        recv_net=recv_net,
        bus_load=bus_load,
        bus_line_recv=bus_line_recv,
        bus_line_send=bus_line_send,
        bus_source=bus_source,
        vr_line_pct=vr_line_pct,
        vr_total_pct=vr_total_pct,
        v_nl_line_ll_kv=v_nl_line_ll_kv,
        efficiency_line_pct=eff_line,
        efficiency_total_pct=eff_total,
        p_loss_line_w=p_loss_line,
        q_loss_line_var=q_loss_line,
        p_loss_total_w=p_loss_total,
        q_loss_total_var=q_loss_total,
        power_angle_deg=power_angle_deg,
        sil_mw=sil_mw,
        sil_ratio=sil_ratio,
        ferranti_detected=ferranti_detected,
        x_km=x_km,
        v_profile_kv=v_profile_kv,
        v_profile_pu=v_profile_pu,
        i_profile_a=i_profile_a,
        angle_profile_deg=angle_profile_deg,
        p_profile_mw=p_profile_mw,
        steps_text="\n".join(lines),
        summary_rows=summary_rows,
    )
