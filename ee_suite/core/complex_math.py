"""Robust complex number parsing, validation, formatting, and arithmetic for EE."""

from __future__ import annotations

import cmath
import math
import re
from typing import Tuple

# Matches polar form: r∠θ, r<θ, r@θ (with optional degree symbol / spaces)
_POLAR_RE = re.compile(
    r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
    r"\s*(?:∠|<|@|deg|/_)\s*"
    r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(?:°|deg)?\s*$",
    re.IGNORECASE,
)

# Matches pure real number
_REAL_RE = re.compile(
    r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*$"
)

# Matches pure imaginary: j5, -j3.2, +j, -j, 5j, -3.2j
_IMAG_J_FIRST_RE = re.compile(
    r"^\s*([+-]?)\s*[ji]\s*((?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)?\s*$",
    re.IGNORECASE,
)
_IMAG_J_LAST_RE = re.compile(
    r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*[ji]\s*$",
    re.IGNORECASE,
)

# Matches rectangular a ± jb or a ± bj
_RECT_J_FIRST_RE = re.compile(
    r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
    r"\s*([+-])\s*[ji]\s*((?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)?\s*$",
    re.IGNORECASE,
)
_RECT_J_LAST_RE = re.compile(
    r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
    r"\s*([+-])\s*((?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*[ji]\s*$",
    re.IGNORECASE,
)


def parse_complex(text: str, field_name: str = "Value", allow_polar: bool = True) -> complex:
    """Parse a string representing a real, rectangular (R±jX), or polar (r∠θ°) number.

    Supported formats:
      - Pure resistive/real:  '10', '4.7', '-2.5', '1e3'
      - Pure reactive/imag:   'j5', '-j12.5', '5j', 'j'
      - Rectangular:          '3+j4', '10 - j6', '3+4j', '-2.5+j1.2'
      - Polar (degrees):      '5∠30', '5<30', '10@-53.13°'
    """
    if text is None:
        raise ValueError(f"{field_name}: Input cannot be empty.")

    cleaned = text.strip().replace("Ω", "").replace("ohm", "").replace("OHM", "").strip()
    if not cleaned:
        raise ValueError(f"{field_name}: Input cannot be empty.")

    # Replace unicode minus with ASCII hyphen
    cleaned = cleaned.replace("−", "-").replace("–", "-")

    # 1. Polar form
    if allow_polar:
        m = _POLAR_RE.match(cleaned)
        if m:
            mag = float(m.group(1))
            ang_deg = float(m.group(2))
            if mag < 0:
                # Allow negative magnitude by flipping angle 180 deg, mathematically valid
                mag = abs(mag)
                ang_deg += 180.0
            return from_polar(mag, ang_deg)

    # 2. Pure real
    m = _REAL_RE.match(cleaned)
    if m:
        return complex(float(m.group(1)), 0.0)

    # 3. Rectangular a ± jb
    m = _RECT_J_FIRST_RE.match(cleaned)
    if m:
        re_val = float(m.group(1))
        sign = -1.0 if m.group(2) == "-" else 1.0
        im_mag = float(m.group(3)) if m.group(3) else 1.0
        return complex(re_val, sign * im_mag)

    # 4. Rectangular a ± bj
    m = _RECT_J_LAST_RE.match(cleaned)
    if m:
        re_val = float(m.group(1))
        sign = -1.0 if m.group(2) == "-" else 1.0
        im_mag = float(m.group(3))
        return complex(re_val, sign * im_mag)

    # 5. Pure imaginary ±jb or ±bj
    m = _IMAG_J_FIRST_RE.match(cleaned)
    if m:
        sign = -1.0 if m.group(1) == "-" else 1.0
        im_mag = float(m.group(2)) if m.group(2) else 1.0
        return complex(0.0, sign * im_mag)

    m = _IMAG_J_LAST_RE.match(cleaned)
    if m:
        return complex(0.0, float(m.group(1)))

    examples = "10, 3+j4, 10-j6, j8" + (", 5∠30, 5<-45" if allow_polar else "")
    raise ValueError(
        f"{field_name}: Invalid impedance/complex format '{text.strip()}'.\n"
        f"Expected formats: {examples}"
    )


def detect_format(text: str) -> str:
    """Detect whether input string is 'polar', 'rect', 'real', or 'invalid'."""
    cleaned = (text or "").strip().replace("−", "-").replace("–", "-")
    if not cleaned:
        return "invalid"
    if _POLAR_RE.match(cleaned):
        return "polar"
    if _REAL_RE.match(cleaned):
        return "real"
    if (
        _RECT_J_FIRST_RE.match(cleaned)
        or _RECT_J_LAST_RE.match(cleaned)
        or _IMAG_J_FIRST_RE.match(cleaned)
        or _IMAG_J_LAST_RE.match(cleaned)
    ):
        return "rect"
    return "invalid"


def from_polar(magnitude: float, angle_deg: float) -> complex:
    """Create a complex number from polar magnitude and angle in degrees."""
    rad = math.radians(angle_deg)
    return complex(magnitude * math.cos(rad), magnitude * math.sin(rad))


def to_polar(z: complex) -> Tuple[float, float]:
    """Return (magnitude, angle_deg) with angle normalized to (-180, 180]."""
    mag = abs(z)
    if mag < 1e-15:
        return 0.0, 0.0
    ang = math.degrees(cmath.phase(z))
    if abs(ang + 180.0) < 1e-12:
        ang = 180.0
    if abs(ang) < 1e-12:
        ang = 0.0
    return mag, ang


def _clean_zero(val: float, tol: float = 1e-12) -> float:
    return 0.0 if abs(val) < tol else val


def format_num(val: float, precision: int = 4, strip_zeros: bool = False) -> str:
    """Format a real float cleanly without -0.0."""
    v = _clean_zero(val)
    if abs(v) >= 1e7 or (0 < abs(v) < 1e-4):
        s = f"{v:.{precision}e}"
    else:
        s = f"{v:.{precision}f}"
        if strip_zeros and "." in s:
            s = s.rstrip("0").rstrip(".")
    return s


def format_rect(
    z: complex,
    precision: int = 4,
    unit: str = "",
    pure_real_omit_j: bool = False,
) -> str:
    """Format complex number in rectangular form: a + jb or a - jb."""
    re_v = _clean_zero(z.real)
    im_v = _clean_zero(z.imag)

    if pure_real_omit_j and im_v == 0.0:
        core = format_num(re_v, precision)
    else:
        sign = "-" if im_v < 0 else "+"
        core = f"{format_num(re_v, precision)} {sign} j{format_num(abs(im_v), precision)}"

    return f"{core} {unit}".strip()


def format_polar(z: complex, precision: int = 4, unit: str = "") -> str:
    """Format complex number in polar form: r ∠ θ°."""
    mag, ang = to_polar(z)
    core = f"{format_num(mag, precision)} ∠ {format_num(ang, min(precision, 3))}°"
    return f"{core} {unit}".strip()


def format_both(z: complex, precision: int = 4, unit: str = "") -> str:
    """Format complex number showing both rectangular and polar forms."""
    r = format_rect(z, precision)
    p = format_polar(z, precision)
    u = f" {unit}" if unit else ""
    return f"{r}{u}   [{p}{u}]"


def is_purely_resistive(z: complex, tol: float = 1e-9) -> bool:
    """Check if impedance has negligible reactive component."""
    return abs(z.imag) <= tol * max(1.0, abs(z.real))


def parallel(*impedances: complex) -> complex:
    """Compute equivalent parallel impedance of one or more complex impedances."""
    if not impedances:
        raise ValueError("At least one impedance is required for parallel combination.")
    if len(impedances) == 1:
        return impedances[0]

    # If any branch is a dead short (|Z| == 0), parallel equivalent is 0
    for z in impedances:
        if abs(z) < 1e-15:
            return 0.0 + 0.0j

    y_total = sum(1.0 / z for z in impedances)
    if abs(y_total) < 1e-15:
        raise ZeroDivisionError(
            "Parallel resonance / open-circuit condition: total admittance Y_total = 0."
        )
    return 1.0 / y_total


def complex_op(a: complex, b: complex, op: str) -> complex:
    """Execute basic complex arithmetic: '+', '-', '*', '/'."""
    if op == "+":
        return a + b
    if op == "-":
        return a - b
    if op == "*":
        return a * b
    if op == "/":
        if abs(b) < 1e-15:
            raise ZeroDivisionError("Division by zero (divisor magnitude is 0).")
        return a / b
    raise ValueError(f"Unsupported operation: {op}")
