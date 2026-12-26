"""
SOC Estimator — Coulomb Counting
==================================
Implements reference Coulomb-counting SOC estimation independent of
the battery model's internal state.

Sign convention
---------------
  I > 0 : Discharge  →  SOC decreases
  I < 0 : Charge     →  SOC increases

SOC update
----------
  SOC_next = SOC_prev - (I × Δt / 3600) / Q_nom × 100  [% per step]

Limitations (documented)
------------------------
  - Accuracy depends on: correct initial SOC, accurate current measurement,
    accurate capacity, and precise timing.
  - Accumulated integration error grows over time.
  - No drift correction without a reference voltage or OCV measurement.
  - Temperature effects on capacity are not modelled.
"""

from __future__ import annotations

import numpy as np


class CoulombCounter:
    """Standalone Coulomb-counting SOC estimator.

    Separate from the battery model so it can also process measured
    current data (hardware or MATLAB import).
    """

    def __init__(
        self,
        capacity_Ah: float,
        initial_soc_percent: float = 100.0,
    ):
        if capacity_Ah <= 0:
            raise ValueError(f"capacity_Ah must be positive, got {capacity_Ah}")
        if not (0.0 <= initial_soc_percent <= 100.0):
            raise ValueError(
                f"initial_soc_percent must be in [0, 100], got {initial_soc_percent}"
            )
        self._capacity_Ah = float(capacity_Ah)
        self._soc_pct = float(initial_soc_percent)

    @property
    def soc_percent(self) -> float:
        """Current SOC estimate [%]."""
        return self._soc_pct

    @property
    def soc_frac(self) -> float:
        """Current SOC estimate [0.0, 1.0]."""
        return self._soc_pct / 100.0

    def update(self, current_A: float, dt_s: float) -> float:
        """Update SOC estimate with one current sample.

        Parameters
        ----------
        current_A : float
            Current [A]. Positive = discharge.
        dt_s : float
            Time step [s]. Must be > 0.

        Returns
        -------
        soc_pct : float
            Updated SOC estimate [%].
        """
        if dt_s <= 0:
            raise ValueError(f"dt_s must be positive, got {dt_s}")

        # Coulomb counting: negative for discharge (I > 0)
        delta_soc_pct = -(current_A * dt_s / 3600.0) / self._capacity_Ah * 100.0
        self._soc_pct = float(np.clip(self._soc_pct + delta_soc_pct, 0.0, 100.0))
        return self._soc_pct

    def reset(self, initial_soc_percent: float = 100.0):
        """Reset to a known initial SOC."""
        if not (0.0 <= initial_soc_percent <= 100.0):
            raise ValueError(
                f"initial_soc_percent must be in [0, 100], got {initial_soc_percent}"
            )
        self._soc_pct = float(initial_soc_percent)

    @staticmethod
    def from_current_array(
        current_array_A: list[float],
        dt_s: float,
        capacity_Ah: float,
        initial_soc_percent: float = 100.0,
    ) -> list[float]:
        """Vectorised Coulomb counting over a current array.

        Returns a list of SOC values [%] for each sample.
        """
        counter = CoulombCounter(capacity_Ah, initial_soc_percent)
        results: list[float] = []
        for i in current_array_A:
            soc = counter.update(i, dt_s)
            results.append(soc)
        return results
