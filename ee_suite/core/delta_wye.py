"""Delta (Δ) <-> Wye (Y / Star) Impedance Conversion Engine.

Supports:
  - Pure resistive (R) and complex impedance (R + jX or r∠θ°)
  - Bidirectional conversion (Delta -> Wye and Wye -> Delta)
  - Balanced and unbalanced three-terminal networks
  - Step-by-step derivations with exact formulas and round-trip verification
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from .complex_math import (
    format_both,
    format_num,
    format_polar,
    format_rect,
    is_purely_resistive,
    to_polar,
)
from .units import from_si, to_si


@dataclass
class DeltaWyeResult:
    """Complete result of a Delta <-> Wye transformation."""

    direction: str                  # "delta_to_wye" or "wye_to_delta"
    unit: str                       # Display unit (e.g. "Ω", "kΩ", "mΩ")
    is_balanced: bool
    is_resistive: bool

    # Values in SI Ohms
    zab_si: complex
    zbc_si: complex
    zca_si: complex
    za_si: complex
    zb_si: complex
    zc_si: complex

    # Intermediate values in SI
    intermediate_label: str         # "Z_sum = Zab + Zbc + Zca" or "Z_prod = ZaZb + ZbZc + ZcZa"
    intermediate_si: complex

    # Verification residual (max round-trip error in SI Ohms)
    round_trip_error: float

    # Step-by-step text & structured export rows
    steps_text: str
    summary_rows: List[Tuple[str, str, str]] = field(default_factory=list)

    def in_unit(self, z_si: complex) -> complex:
        return from_si(z_si, self.unit, "impedance")

    @property
    def delta_display(self) -> Dict[str, complex]:
        return {
            "Zab": self.in_unit(self.zab_si),
            "Zbc": self.in_unit(self.zbc_si),
            "Zca": self.in_unit(self.zca_si),
        }

    @property
    def wye_display(self) -> Dict[str, complex]:
        return {
            "Za": self.in_unit(self.za_si),
            "Zb": self.in_unit(self.zb_si),
            "Zc": self.in_unit(self.zc_si),
        }


def _check_balanced(z1: complex, z2: complex, z3: complex, tol: float = 1e-6) -> bool:
    scale = max(abs(z1), abs(z2), abs(z3), 1.0)
    return abs(z1 - z2) <= tol * scale and abs(z2 - z3) <= tol * scale


def delta_to_wye(
    zab: complex,
    zbc: complex,
    zca: complex,
    unit: str = "Ω",
    precision: int = 4,
) -> DeltaWyeResult:
    """Convert Delta impedances (Zab, Zbc, Zca) into equivalent Wye (Za, Zb, Zc).

    Formulas:
      Z_sum = Zab + Zbc + Zca
      Za = (Zab · Zca) / Z_sum
      Zb = (Zab · Zbc) / Z_sum
      Zc = (Zbc · Zca) / Z_sum
    """
    zab_si = to_si(zab, unit, "impedance")
    zbc_si = to_si(zbc, unit, "impedance")
    zca_si = to_si(zca, unit, "impedance")

    z_sum_si = zab_si + zbc_si + zca_si
    if abs(z_sum_si) < 1e-15:
        raise ZeroDivisionError(
            "Singular Delta network: Zab + Zbc + Zca = 0.\n"
            "Delta -> Wye conversion is undefined when the loop sum is zero "
            "(series resonance condition around the Delta loop)."
        )

    za_si = (zab_si * zca_si) / z_sum_si
    zb_si = (zab_si * zbc_si) / z_sum_si
    zc_si = (zbc_si * zca_si) / z_sum_si

    # Round-trip verification (when all Wye branches are non-zero)
    rt_err = 0.0
    if min(abs(za_si), abs(zb_si), abs(zc_si)) > 1e-15:
        zp = za_si * zb_si + zb_si * zc_si + zc_si * za_si
        rt_err = max(
            abs(zp / zc_si - zab_si),
            abs(zp / za_si - zbc_si),
            abs(zp / zb_si - zca_si),
        )

    balanced = _check_balanced(zab_si, zbc_si, zca_si)
    resistive = (
        is_purely_resistive(zab_si)
        and is_purely_resistive(zbc_si)
        and is_purely_resistive(zca_si)
    )

    # Display-unit values
    z_sum_u = from_si(z_sum_si, unit, "impedance")
    za_u = from_si(za_si, unit, "impedance")
    zb_u = from_si(zb_si, unit, "impedance")
    zc_u = from_si(zc_si, unit, "impedance")

    fmt_r = lambda z: format_rect(z, precision, pure_real_omit_j=resistive)
    fmt_p = lambda z: format_polar(z, precision)

    net_type = "Balanced" if balanced else "Unbalanced"
    mode_type = "Purely Resistive (DC / Unity PF)" if resistive else "Complex Impedance (AC)"

    lines = [
        "DELTA (Δ)  →  WYE (Y / Star) TRANSFORMATION",
        f"Network Classification : {net_type}  |  {mode_type}",
        f"Impedance Unit         : {unit}",
        "",
        "1. GIVEN DELTA IMPEDANCES",
        f"   Zab = {format_both(zab, precision, unit)}",
        f"   Zbc = {format_both(zbc, precision, unit)}",
        f"   Zca = {format_both(zca, precision, unit)}",
        "",
        "2. FORMULAS",
        "   Z_Σ = Zab + Zbc + Zca",
        "   Za  = (Zab × Zca) / Z_Σ",
        "   Zb  = (Zab × Zbc) / Z_Σ",
        "   Zc  = (Zbc × Zca) / Z_Σ",
    ]
    if balanced:
        lines.append("   (Balanced shortcut:  Zy = ZΔ / 3)")

    lines += [
        "",
        "3. STEP-BY-STEP COMPUTATION",
        f"   Z_Σ = ({fmt_r(zab)}) + ({fmt_r(zbc)}) + ({fmt_r(zca)})",
        f"       = {format_both(z_sum_u, precision, unit)}",
        "",
        f"   Za  = ({fmt_r(zab)}) × ({fmt_r(zca)}) / ({fmt_r(z_sum_u)})",
        f"       = {fmt_r(za_u)} {unit}",
        f"       = {fmt_p(za_u)} {unit}",
        "",
        f"   Zb  = ({fmt_r(zab)}) × ({fmt_r(zbc)}) / ({fmt_r(z_sum_u)})",
        f"       = {fmt_r(zb_u)} {unit}",
        f"       = {fmt_p(zb_u)} {unit}",
        "",
        f"   Zc  = ({fmt_r(zbc)}) × ({fmt_r(zca)}) / ({fmt_r(z_sum_u)})",
        f"       = {fmt_r(zc_u)} {unit}",
        f"       = {fmt_p(zc_u)} {unit}",
        "",
        "4. NUMERICAL VERIFICATION",
        f"   Round-trip inverse error max|ΔZ| = {rt_err:.3e} Ω",
    ]

    summary_rows = [
        ("Conversion", "Delta (Δ) -> Wye (Y)", f"{net_type} / {mode_type}"),
        ("Zab (Input)", f"{fmt_r(zab)} {unit}", f"{fmt_p(zab)} {unit}"),
        ("Zbc (Input)", f"{fmt_r(zbc)} {unit}", f"{fmt_p(zbc)} {unit}"),
        ("Zca (Input)", f"{fmt_r(zca)} {unit}", f"{fmt_p(zca)} {unit}"),
        ("Z_sum (Zab+Zbc+Zca)", f"{fmt_r(z_sum_u)} {unit}", f"{fmt_p(z_sum_u)} {unit}"),
        ("Za (Result)", f"{fmt_r(za_u)} {unit}", f"{fmt_p(za_u)} {unit}"),
        ("Zb (Result)", f"{fmt_r(zb_u)} {unit}", f"{fmt_p(zb_u)} {unit}"),
        ("Zc (Result)", f"{fmt_r(zc_u)} {unit}", f"{fmt_p(zc_u)} {unit}"),
    ]

    return DeltaWyeResult(
        direction="delta_to_wye",
        unit=unit,
        is_balanced=balanced,
        is_resistive=resistive,
        zab_si=zab_si,
        zbc_si=zbc_si,
        zca_si=zca_si,
        za_si=za_si,
        zb_si=zb_si,
        zc_si=zc_si,
        intermediate_label="Z_Σ = Zab + Zbc + Zca",
        intermediate_si=z_sum_si,
        round_trip_error=rt_err,
        steps_text="\n".join(lines),
        summary_rows=summary_rows,
    )


def wye_to_delta(
    za: complex,
    zb: complex,
    zc: complex,
    unit: str = "Ω",
    precision: int = 4,
) -> DeltaWyeResult:
    """Convert Wye impedances (Za, Zb, Zc) into equivalent Delta (Zab, Zbc, Zca).

    Formulas:
      Z_P = Za·Zb + Zb·Zc + Zc·Za
      Zab = Z_P / Zc
      Zbc = Z_P / Za
      Zca = Z_P / Zb
    """
    za_si = to_si(za, unit, "impedance")
    zb_si = to_si(zb, unit, "impedance")
    zc_si = to_si(zc, unit, "impedance")

    for name, val in (("Za", za_si), ("Zb", zb_si), ("Zc", zc_si)):
        if abs(val) < 1e-15:
            raise ZeroDivisionError(
                f"Cannot convert Wye -> Delta when branch {name} = 0 Ω.\n"
                "All three Wye branch impedances must be non-zero."
            )

    zp_si = za_si * zb_si + zb_si * zc_si + zc_si * za_si
    zab_si = zp_si / zc_si
    zbc_si = zp_si / za_si
    zca_si = zp_si / zb_si

    # Round-trip verification
    rt_err = 0.0
    z_sum = zab_si + zbc_si + zca_si
    if abs(z_sum) > 1e-15:
        rt_err = max(
            abs((zab_si * zca_si) / z_sum - za_si),
            abs((zab_si * zbc_si) / z_sum - zb_si),
            abs((zbc_si * zca_si) / z_sum - zc_si),
        )

    balanced = _check_balanced(za_si, zb_si, zc_si)
    resistive = (
        is_purely_resistive(za_si)
        and is_purely_resistive(zb_si)
        and is_purely_resistive(zc_si)
    )

    # Display-unit values
    zp_u = za * zb + zb * zc + zc * za
    zab_u = from_si(zab_si, unit, "impedance")
    zbc_u = from_si(zbc_si, unit, "impedance")
    zca_u = from_si(zca_si, unit, "impedance")

    fmt_r = lambda z: format_rect(z, precision, pure_real_omit_j=resistive)
    fmt_p = lambda z: format_polar(z, precision)

    net_type = "Balanced" if balanced else "Unbalanced"
    mode_type = "Purely Resistive (DC / Unity PF)" if resistive else "Complex Impedance (AC)"

    lines = [
        "WYE (Y / Star)  →  DELTA (Δ) TRANSFORMATION",
        f"Network Classification : {net_type}  |  {mode_type}",
        f"Impedance Unit         : {unit}",
        "",
        "1. GIVEN WYE IMPEDANCES",
        f"   Za = {format_both(za, precision, unit)}",
        f"   Zb = {format_both(zb, precision, unit)}",
        f"   Zc = {format_both(zc, precision, unit)}",
        "",
        "2. FORMULAS",
        "   Z_P = Za·Zb + Zb·Zc + Zc·Za",
        "   Zab = Z_P / Zc",
        "   Zbc = Z_P / Za",
        "   Zca = Z_P / Zb",
    ]
    if balanced:
        lines.append("   (Balanced shortcut:  ZΔ = 3 × Zy)")

    lines += [
        "",
        "3. STEP-BY-STEP COMPUTATION",
        f"   Z_P = ({fmt_r(za)})({fmt_r(zb)}) + ({fmt_r(zb)})({fmt_r(zc)}) + ({fmt_r(zc)})({fmt_r(za)})",
        f"       = {format_both(zp_u, precision, unit + '²')}",
        "",
        f"   Zab = Z_P / ({fmt_r(zc)})",
        f"       = {fmt_r(zab_u)} {unit}",
        f"       = {fmt_p(zab_u)} {unit}",
        "",
        f"   Zbc = Z_P / ({fmt_r(za)})",
        f"       = {fmt_r(zbc_u)} {unit}",
        f"       = {fmt_p(zbc_u)} {unit}",
        "",
        f"   Zca = Z_P / ({fmt_r(zb)})",
        f"       = {fmt_r(zca_u)} {unit}",
        f"       = {fmt_p(zca_u)} {unit}",
        "",
        "4. NUMERICAL VERIFICATION",
        f"   Round-trip inverse error max|ΔZ| = {rt_err:.3e} Ω",
    ]

    summary_rows = [
        ("Conversion", "Wye (Y) -> Delta (Δ)", f"{net_type} / {mode_type}"),
        ("Za (Input)", f"{fmt_r(za)} {unit}", f"{fmt_p(za)} {unit}"),
        ("Zb (Input)", f"{fmt_r(zb)} {unit}", f"{fmt_p(zb)} {unit}"),
        ("Zc (Input)", f"{fmt_r(zc)} {unit}", f"{fmt_p(zc)} {unit}"),
        ("Z_P (ZaZb+ZbZc+ZcZa)", f"{fmt_r(zp_u)} {unit}²", f"{fmt_p(zp_u)} {unit}²"),
        ("Zab (Result)", f"{fmt_r(zab_u)} {unit}", f"{fmt_p(zab_u)} {unit}"),
        ("Zbc (Result)", f"{fmt_r(zbc_u)} {unit}", f"{fmt_p(zbc_u)} {unit}"),
        ("Zca (Result)", f"{fmt_r(zca_u)} {unit}", f"{fmt_p(zca_u)} {unit}"),
    ]

    return DeltaWyeResult(
        direction="wye_to_delta",
        unit=unit,
        is_balanced=balanced,
        is_resistive=resistive,
        zab_si=zab_si,
        zbc_si=zbc_si,
        zca_si=zca_si,
        za_si=za_si,
        zb_si=zb_si,
        zc_si=zc_si,
        intermediate_label="Z_P = ZaZb + ZbZc + ZcZa",
        intermediate_si=zp_si,
        round_trip_error=rt_err,
        steps_text="\n".join(lines),
        summary_rows=summary_rows,
    )
