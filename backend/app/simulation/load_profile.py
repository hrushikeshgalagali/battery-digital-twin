"""
Load Profile Generator
=======================
Generates current profiles [A] for battery simulation.
Positive current = discharge, negative = charge.

Available profiles
------------------
1. constant_low      — constant 0.5 C (1.0 A for 2 Ah cell)
2. constant_moderate — constant 1.0 C (2.0 A)
3. step_load         — step up mid-way through
4. pulsed_load       — periodic on/off pulses
5. variable_load     — smooth sinusoidal variation
6. custom            — user-supplied list of (time_s, current_A) breakpoints
"""

from __future__ import annotations

import math
from typing import List, Tuple


ProfilePoint = Tuple[float, float]  # (time_s, current_A)


def constant_low(duration_s: float, dt: float, capacity_Ah: float = 2.0) -> List[float]:
    """0.5 C constant discharge."""
    current = 0.5 * capacity_Ah
    n = max(1, int(duration_s / dt))
    return [current] * n


def constant_moderate(duration_s: float, dt: float, capacity_Ah: float = 2.0) -> List[float]:
    """1.0 C constant discharge."""
    current = 1.0 * capacity_Ah
    n = max(1, int(duration_s / dt))
    return [current] * n


def step_load(duration_s: float, dt: float, capacity_Ah: float = 2.0) -> List[float]:
    """0.5 C for first half, 1.5 C for second half."""
    n = max(1, int(duration_s / dt))
    mid = n // 2
    low = 0.5 * capacity_Ah
    high = 1.5 * capacity_Ah
    return [low] * mid + [high] * (n - mid)


def pulsed_load(duration_s: float, dt: float, capacity_Ah: float = 2.0,
                pulse_on_s: float = 10.0, pulse_off_s: float = 5.0) -> List[float]:
    """Alternating discharge pulses (1.0 C on / 0 A off)."""
    current_on = 1.0 * capacity_Ah
    n = max(1, int(duration_s / dt))
    result: List[float] = []
    cycle_s = pulse_on_s + pulse_off_s
    for i in range(n):
        t = i * dt
        phase = t % cycle_s
        result.append(current_on if phase < pulse_on_s else 0.0)
    return result


def variable_load(duration_s: float, dt: float, capacity_Ah: float = 2.0) -> List[float]:
    """Sinusoidally varying load between 0.2 C and 1.2 C."""
    low_c = 0.2 * capacity_Ah
    high_c = 1.2 * capacity_Ah
    n = max(1, int(duration_s / dt))
    result: List[float] = []
    for i in range(n):
        t = i * dt
        # period ≈ 120 s
        c = low_c + (high_c - low_c) * 0.5 * (1 + math.sin(2 * math.pi * t / 120.0))
        result.append(c)
    return result


def from_breakpoints(
    breakpoints: List[ProfilePoint],
    duration_s: float,
    dt: float,
) -> List[float]:
    """Interpolate a custom load from (time_s, current_A) breakpoints.

    Breakpoints need not cover the full duration. The last value is
    held constant beyond the last breakpoint.
    """
    if not breakpoints:
        raise ValueError("breakpoints must not be empty")

    n = max(1, int(duration_s / dt))
    bp_sorted = sorted(breakpoints, key=lambda p: p[0])
    result: List[float] = []

    for i in range(n):
        t = i * dt
        # Find surrounding breakpoints
        val = bp_sorted[-1][1]  # default: last value
        for j in range(len(bp_sorted) - 1):
            t0, c0 = bp_sorted[j]
            t1, c1 = bp_sorted[j + 1]
            if t0 <= t <= t1:
                frac = (t - t0) / (t1 - t0) if (t1 - t0) > 0 else 0.0
                val = c0 + frac * (c1 - c0)
                break
            elif t < t0:
                val = bp_sorted[0][1]
                break
        result.append(float(val))

    return result


PROFILE_BUILDERS = {
    "constant_low": constant_low,
    "constant_moderate": constant_moderate,
    "step_load": step_load,
    "pulsed_load": pulsed_load,
    "variable_load": variable_load,
}


def build_profile(
    name: str,
    duration_s: float,
    dt: float,
    capacity_Ah: float = 2.0,
    custom_breakpoints: List[ProfilePoint] | None = None,
) -> List[float]:
    """Return a list of current samples [A] for the requested profile.

    Parameters
    ----------
    name : str
        Profile name. One of PROFILE_BUILDERS keys or 'custom'.
    duration_s : float
        Total simulation duration [s].
    dt : float
        Sample interval [s].
    capacity_Ah : float
        Pack capacity [Ah] used for C-rate scaling.
    custom_breakpoints : list of (time_s, current_A), optional
        Required when name == 'custom'.
    """
    if name == "custom":
        if not custom_breakpoints:
            raise ValueError("custom_breakpoints required for custom profile")
        return from_breakpoints(custom_breakpoints, duration_s, dt)
    if name not in PROFILE_BUILDERS:
        raise ValueError(f"Unknown profile '{name}'. Choose from: {list(PROFILE_BUILDERS)}")
    return PROFILE_BUILDERS[name](duration_s, dt, capacity_Ah)
