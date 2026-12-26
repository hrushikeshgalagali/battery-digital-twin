"""
CSV Logger
===========
Async CSV writer for experiment data.
Uses the standard-library worker thread for non-blocking I/O.
"""

from __future__ import annotations

import csv
import os
from typing import Any, Optional

import asyncio


HEADER = [
    "timestamp_utc",
    "elapsed_s",
    "pack_voltage_V",
    "current_A",
    "power_W",
    "reference_soc_percent",
    "ai_soc_percent",
    "soc_error_percent",
    "step_index",
]


class CsvLogger:
    """Async CSV logger. Writes header on first row."""

    def __init__(self, path: str):
        self.path = path
        self._header_written = False

    async def write_row(self, point) -> None:
        """Append a MeasurementPoint as a CSV row."""
        row = [
            point.timestamp_utc,
            point.elapsed_s,
            point.pack_voltage_V,
            point.current_A,
            point.power_W,
            point.reference_soc_percent,
            point.ai_soc_percent if point.ai_soc_percent is not None else "",
            point.soc_error_percent if point.soc_error_percent is not None else "",
            point.step_index,
        ]
        def append():
            with open(self.path, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                if not self._header_written and f.tell() == 0:
                    writer.writerow(HEADER)
                writer.writerow(row)
                self._header_written = True
        await asyncio.to_thread(append)
