"""Unit conversion and engineering notation utilities."""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

# Mapping of quantity -> {unit_label: multiplier_to_SI_base}
UNIT_TABLES: Dict[str, Dict[str, float]] = {
    "voltage": {
        "mV": 1e-3,
        "V": 1.0,
        "kV": 1e3,
        "MV": 1e6,
    },
    "current": {
        "µA": 1e-6,
        "mA": 1e-3,
        "A": 1.0,
        "kA": 1e3,
    },
    "impedance": {
        "mΩ": 1e-3,
        "Ω": 1.0,
        "kΩ": 1e3,
        "MΩ": 1e6,
    },
    "admittance": {
        "µS": 1e-6,
        "mS": 1e-3,
        "S": 1.0,
    },
    "active_power": {
        "mW": 1e-3,
        "W": 1.0,
        "kW": 1e3,
        "MW": 1e6,
        "GW": 1e9,
    },
    "reactive_power": {
        "mvar": 1e-3,
        "var": 1.0,
        "kvar": 1e3,
        "Mvar": 1e6,
        "Gvar": 1e9,
    },
    "apparent_power": {
        "mVA": 1e-3,
        "VA": 1.0,
        "kVA": 1e3,
        "MVA": 1e6,
        "GVA": 1e9,
    },
    "inductance": {
        "nH": 1e-9,
        "µH": 1e-6,
        "mH": 1e-3,
        "H": 1.0,
    },
    "capacitance": {
        "pF": 1e-12,
        "nF": 1e-9,
        "µF": 1e-6,
        "mF": 1e-3,
        "F": 1.0,
    },
    "frequency": {
        "Hz": 1.0,
        "kHz": 1e3,
        "MHz": 1e6,
    },
    "length": {
        "m": 1e-3,      # base unit for transmission lines is km
        "km": 1.0,
        "mi": 1.609344,
    },
    "time": {
        "µs": 1e-6,
        "ms": 1e-3,
        "s": 1.0,
    },
}

SI_PREFIXES: List[Tuple[float, str]] = [
    (1e9, "G"),
    (1e6, "M"),
    (1e3, "k"),
    (1.0, ""),
    (1e-3, "m"),
    (1e-6, "µ"),
    (1e-9, "n"),
    (1e-12, "p"),
]


def get_units(quantity: str) -> List[str]:
    """Return ordered list of supported unit labels for a physical quantity."""
    if quantity not in UNIT_TABLES:
        raise KeyError(f"Unknown unit quantity: {quantity}")
    return list(UNIT_TABLES[quantity].keys())


def unit_factor(unit: str, quantity: str) -> float:
    """Return multiplier converting `unit` into the SI base unit for `quantity`."""
    table = UNIT_TABLES.get(quantity)
    if table is None:
        raise KeyError(f"Unknown unit quantity: {quantity}")
    if unit not in table:
        raise ValueError(f"Invalid unit '{unit}' for quantity '{quantity}'. Valid: {list(table)}")
    return table[unit]


def to_si(value: float | complex, unit: str, quantity: str) -> float | complex:
    """Convert value from `unit` to base SI unit."""
    return value * unit_factor(unit, quantity)


def from_si(value: float | complex, unit: str, quantity: str) -> float | complex:
    """Convert value from base SI unit to `unit`."""
    return value / unit_factor(unit, quantity)


def format_eng(value: float, base_unit: str = "", precision: int = 4) -> str:
    """Format a scalar value in engineering notation with an appropriate SI prefix."""
    if math.isnan(value):
        return f"NaN {base_unit}".strip()
    if math.isinf(value):
        return f"{'-' if value < 0 else ''}∞ {base_unit}".strip()
    if abs(value) < 1e-15:
        return f"{0.0:.{precision}f} {base_unit}".strip()

    abs_val = abs(value)
    for scale, prefix in SI_PREFIXES:
        if abs_val >= scale * 0.999999:
            scaled = value / scale
            return f"{scaled:.{precision}f} {prefix}{base_unit}".strip()

    # Very small fallback
    return f"{value:.{precision}e} {base_unit}".strip()


def auto_scale_time(t_max_s: float) -> Tuple[float, str]:
    """Return (multiplier_from_s, unit_label) for plotting time axis nicely."""
    if t_max_s <= 0:
        return 1.0, "s"
    if t_max_s < 1e-3:
        return 1e6, "µs"
    if t_max_s < 1.0:
        return 1e3, "ms"
    return 1.0, "s"
