"""
Validation Metrics
==================
Computes standard regression metrics for SOC estimation validation.

Usage
-----
  from app.validation.metrics import compute_metrics
  result = compute_metrics(y_true=[...], y_pred=[...])
"""

from __future__ import annotations

import math
from typing import List, Optional

import numpy as np


def compute_metrics(
    y_true: List[float],
    y_pred: List[float],
    label: str = "SOC",
    unit: str = "%",
) -> dict:
    """Compute MAE, RMSE, R², max error, mean error.

    Parameters
    ----------
    y_true : list of float
        Ground-truth values (e.g. reference SOC [%]).
    y_pred : list of float
        Predicted values (e.g. AI SOC [%]).
    label : str
        Metric label for output dict.
    unit : str
        Unit string for display.

    Returns
    -------
    dict with keys: mae, rmse, r2, max_abs_error, mean_error, n_samples.
    """
    if len(y_true) != len(y_pred):
        raise ValueError(
            f"y_true length ({len(y_true)}) != y_pred length ({len(y_pred)})"
        )
    if len(y_true) == 0:
        raise ValueError("Input arrays must not be empty.")

    arr_true = np.array(y_true, dtype=float)
    arr_pred = np.array(y_pred, dtype=float)

    if arr_true.ndim != 1 or arr_pred.ndim != 1 or not np.isfinite(arr_true).all() or not np.isfinite(arr_pred).all():
        raise ValueError("Expected finite one-dimensional inputs.")

    errors = arr_pred - arr_true
    mae = float(np.mean(np.abs(errors)))
    rmse = float(np.sqrt(np.mean(errors ** 2)))
    mean_err = float(np.mean(errors))
    max_abs = float(np.max(np.abs(errors)))

    # R² = 1 - SS_res / SS_tot
    ss_tot = float(np.sum((arr_true - np.mean(arr_true)) ** 2))
    if ss_tot == 0:
        r2 = 1.0 if float(np.sum(errors ** 2)) == 0 else None
    else:
        r2 = 1.0 - float(np.sum(errors ** 2)) / ss_tot

    return {
        "label": label,
        "unit": unit,
        "n_samples": len(y_true),
        "mae": round(mae, 6),
        "rmse": round(rmse, 6),
        "r2": round(r2, 6) if r2 is not None else None,
        "max_abs_error": round(max_abs, 6),
        "mean_error": round(mean_err, 6),
    }
