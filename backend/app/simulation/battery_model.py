"""
Battery Equivalent-Circuit Model
=================================
Models a 3S1P ICR18650 lithium-ion battery pack using a first-order
Thévenin equivalent-circuit model (ECM).

Model topology (per cell, scaled to pack):
  V_terminal = V_OCV(SOC) - I·R0 - V_RC

where:
  V_OCV  : Open-circuit voltage — polynomial fit to SOC
  R0     : Series (ohmic) resistance
  V_RC   : Voltage across R1||C1 RC pair (dynamic polarisation)
  I      : Current (positive = discharge, negative = charge)

Pack configuration: 3 cells in series (3S1P)
  V_pack  = 3 × V_cell
  R_pack  = 3 × R_cell

Default parameters are representative illustrative values for a
generic ICR18650 cell. Replace with characterised values for your
specific cells. Parameters are clearly labelled as illustrative.

Sign convention
---------------
  I > 0 : Discharge (current flows out of battery)
  I < 0 : Charge  (current flows into battery)

SOC update equation (Coulomb counting):
  SOC_next = SOC_prev - (I × Δt / 3600) / Q_nom × 100  [% per step]

References
----------
  Plett, G.L. (2015). Battery Management Systems Vol. 1.
  Artech House.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Tuple

import numpy as np


# ── Default ICR18650 cell parameters (illustrative) ──────────────────────────
# Source: representative values from open literature.
# Replace with cell-specific characterised data for accuracy.

# OCV–SOC polynomial coefficients (cell voltage, SOC 0→1)
# Fitted to a typical ICR18650 OCV curve.
# V_OCV = sum(OCV_POLY[i] * SOC^i) for i = 0..N
OCV_POLY_COEFFS = [
    3.004,      # constant term (empty cell ~3.00 V)
    4.330,      # linear
   -10.273,     # quadratic
    11.203,     # cubic
   -4.066,      # quartic (~4.20 V at full charge)
]


def ocv_from_soc(soc_frac: float) -> float:
    """Return cell OCV [V] for SOC in [0, 1].

    Polynomial model fitted to a typical ICR18650 open-circuit voltage curve.
    SOC = 1.0 → ~4.2 V (fully charged), SOC = 0.0 → ~3.0 V (cut-off).
    """
    soc_frac = float(np.clip(soc_frac, 0.0, 1.0))
    return sum(c * soc_frac**i for i, c in enumerate(OCV_POLY_COEFFS))


@dataclass
class CellParameters:
    """Electrical parameters for a single ICR18650 cell.

    All values are illustrative representative defaults.
    Replace with characterised data from impedance spectroscopy or
    hybrid pulse power characterisation (HPPC) tests.
    """
    # Ohmic (series) resistance [Ω] — typical ~40–100 mΩ for ICR18650
    R0: float = 0.075         # illustrative
    # Polarisation resistance [Ω]
    R1: float = 0.015         # illustrative
    # Polarisation capacitance [F]
    C1: float = 2500.0        # illustrative  (τ1 = R1·C1 ≈ 37.5 s)
    # Nominal capacity [Ah]
    capacity_Ah: float = 2.0  # subject to actual cell test
    # Minimum terminal voltage [V] (cut-off)
    v_min: float = 3.0
    # Maximum terminal voltage [V] (full charge)
    v_max: float = 4.2


@dataclass
class PackConfig:
    """Configuration of the battery pack.

    3S1P ICR18650 nominal pack:
      V_nom = 3 × 3.7 = 11.1 V
      V_max = 3 × 4.2 = 12.6 V
      V_min = 3 × 3.0 =  9.0 V
    """
    series: int = 3
    parallel: int = 1
    cell: CellParameters = field(default_factory=CellParameters)

    @property
    def capacity_Ah(self) -> float:
        return self.cell.capacity_Ah * self.parallel

    @property
    def R0_pack(self) -> float:
        return self.cell.R0 * self.series / self.parallel

    @property
    def R1_pack(self) -> float:
        return self.cell.R1 * self.series / self.parallel

    @property
    def C1_pack(self) -> float:
        return self.cell.C1 * self.parallel / self.series

    @property
    def v_nom(self) -> float:
        return 3.7 * self.series

    @property
    def v_max(self) -> float:
        return self.cell.v_max * self.series

    @property
    def v_min(self) -> float:
        return self.cell.v_min * self.series


class BatteryModel:
    """First-order Thévenin ECM for a Li-ion pack.

    State variables
    ---------------
    soc   : State of charge [0.0, 1.0]
    v_rc  : RC network voltage [V]

    Usage
    -----
    model = BatteryModel(pack_config=PackConfig(), initial_soc=1.0)
    v, soc, power = model.step(current_A=1.0, dt=1.0)
    """

    def __init__(
        self,
        pack_config: PackConfig | None = None,
        initial_soc: float = 1.0,
        noise_std_v: float = 0.0,
        noise_std_i: float = 0.0,
        rng_seed: int | None = None,
    ):
        self.pack = pack_config or PackConfig()

        # Validate initial SOC
        if not (0.0 <= initial_soc <= 1.0):
            raise ValueError(f"initial_soc must be in [0, 1], got {initial_soc}")
        self._soc = float(initial_soc)

        # RC network state (starts at equilibrium = 0 V)
        self._v_rc: float = 0.0

        # Noise parameters
        self.noise_std_v = float(noise_std_v)
        self.noise_std_i = float(noise_std_i)
        self._rng = np.random.default_rng(rng_seed)

        # Time tracking
        self.elapsed_s: float = 0.0
        self.step_count: int = 0

    # ── Read-only state accessors ────────────────────────────────────────────

    @property
    def soc(self) -> float:
        """State of charge [0.0, 1.0]."""
        return self._soc

    @property
    def soc_percent(self) -> float:
        """State of charge [0, 100]."""
        return self._soc * 100.0

    @property
    def ocv_pack(self) -> float:
        """Open-circuit voltage of the pack [V]."""
        return ocv_from_soc(self._soc) * self.pack.series

    # ── Simulation step ──────────────────────────────────────────────────────

    def step(self, current_A: float, dt: float) -> Tuple[float, float, float]:
        """Advance the model by one time step.

        Parameters
        ----------
        current_A : float
            Applied current [A].
            Positive = discharge, negative = charge.
        dt : float
            Time step [s]. Must be > 0.

        Returns
        -------
        v_terminal : float
            Pack terminal voltage [V] (with optional measurement noise).
        soc_frac : float
            Current SOC [0.0, 1.0].
        power_W : float
            Instantaneous power [W] (positive = discharge).

        Notes
        -----
        Euler forward integration is used for the RC network:
          V_RC(k+1) = V_RC(k)·exp(-dt/τ) + I·R1·(1 - exp(-dt/τ))
        This is exact for constant current over dt.
        SOC integration uses Coulomb counting with the correct time conversion.
        """
        if dt <= 0:
            raise ValueError(f"dt must be positive, got {dt}")

        # 1. Add current measurement noise (before state update)
        if self.noise_std_i > 0:
            current_meas = current_A + self._rng.normal(0, self.noise_std_i)
        else:
            current_meas = current_A

        # 2. RC network update (exact zero-order hold for constant I over dt)
        tau1 = self.pack.R1_pack * self.pack.C1_pack
        exp_factor = math.exp(-dt / tau1)
        self._v_rc = (
            self._v_rc * exp_factor
            + current_A * self.pack.R1_pack * (1.0 - exp_factor)
        )

        # 3. SOC update via Coulomb counting (using actual current, not noisy)
        #    SOC decreases for positive (discharge) current
        delta_soc = -(current_A * dt / 3600.0) / self.pack.capacity_Ah
        self._soc = float(np.clip(self._soc + delta_soc, 0.0, 1.0))

        # 4. Terminal voltage calculation
        v_ocv = ocv_from_soc(self._soc) * self.pack.series
        v_terminal = v_ocv - current_A * self.pack.R0_pack - self._v_rc

        # Clamp to physical limits
        v_terminal = float(np.clip(v_terminal, self.pack.v_min, self.pack.v_max))

        # 5. Add voltage measurement noise
        if self.noise_std_v > 0:
            v_terminal += self._rng.normal(0, self.noise_std_v)
            v_terminal = float(np.clip(v_terminal, self.pack.v_min, self.pack.v_max))

        # 6. Power
        power_W = v_terminal * current_meas  # positive = discharge power delivered

        # 7. Advance counters
        self.elapsed_s += dt
        self.step_count += 1

        return v_terminal, self._soc, power_W

    def reset(self, initial_soc: float = 1.0):
        """Reset the model to a fresh initial state."""
        if not (0.0 <= initial_soc <= 1.0):
            raise ValueError(f"initial_soc must be in [0, 1], got {initial_soc}")
        self._soc = float(initial_soc)
        self._v_rc = 0.0
        self.elapsed_s = 0.0
        self.step_count = 0
