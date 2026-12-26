"""
Experiment Runner
=================
Manages simulation lifecycle: start, step, pause, resume, stop.
Runs the battery model asynchronously and stores results for streaming.

Architecture
------------
  - SimulationState: dataclass holding current measured values
  - ExperimentRunner: manages model + logger lifecycle
  - A global singleton is exposed via app.state in main.py

Thread safety
-------------
  Uses asyncio.Lock to prevent concurrent mutation of state.
  Long steps are offloaded to a thread pool executor to avoid blocking the event loop.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

import numpy as np

from app.simulation.battery_model import BatteryModel, PackConfig, CellParameters
from app.simulation.load_profile import build_profile
from app.storage.csv_logger import CsvLogger

logger = logging.getLogger("battery_twin.runner")


class SimStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    ERROR = "error"


@dataclass
class SimulationConfig:
    """All parameters required to start a simulation."""
    experiment_name: str = "experiment"
    series: int = 3
    parallel: int = 1
    capacity_Ah: float = 2.0
    initial_soc_percent: float = 100.0
    duration_s: float = 3600.0
    dt_s: float = 1.0
    load_profile: str = "constant_low"
    custom_breakpoints: Optional[List[List[float]]] = None  # [[t, I], ...]
    noise_std_v: float = 0.005   # V
    noise_std_i: float = 0.010   # A
    rng_seed: Optional[int] = 42
    # Cell parameters (illustrative defaults)
    R0_ohm: float = 0.075
    R1_ohm: float = 0.015
    C1_F: float = 2500.0

    def validate(self):
        errors = []
        if self.capacity_Ah <= 0:
            errors.append("capacity_Ah must be > 0")
        if not (0 <= self.initial_soc_percent <= 100):
            errors.append("initial_soc_percent must be 0–100")
        if self.duration_s <= 0:
            errors.append("duration_s must be > 0")
        if self.dt_s <= 0:
            errors.append("dt_s must be > 0")
        if self.series < 1:
            errors.append("series must be >= 1")
        if self.parallel < 1:
            errors.append("parallel must be >= 1")
        if errors:
            raise ValueError("; ".join(errors))


@dataclass
class MeasurementPoint:
    """A single time-step result."""
    timestamp_utc: str
    elapsed_s: float
    pack_voltage_V: float
    current_A: float
    power_W: float
    reference_soc_percent: float
    ai_soc_percent: Optional[float]
    soc_error_percent: Optional[float]
    step_index: int


@dataclass
class SimulationState:
    """Live state of the running simulation."""
    status: SimStatus = SimStatus.IDLE
    experiment_id: str = ""
    experiment_name: str = ""
    config: Optional[SimulationConfig] = None
    current: Optional[MeasurementPoint] = None
    progress_percent: float = 0.0
    total_steps: int = 0
    completed_steps: int = 0
    start_time_utc: Optional[str] = None
    end_time_utc: Optional[str] = None
    error_message: Optional[str] = None
    csv_path: Optional[str] = None
    history: List[MeasurementPoint] = field(default_factory=list)
    MAX_HISTORY: int = 3600  # keep last 1 h at 1 Hz

    def push(self, point: MeasurementPoint):
        self.current = point
        self.history.append(point)
        if len(self.history) > self.MAX_HISTORY:
            self.history = self.history[-self.MAX_HISTORY:]


class ExperimentRunner:
    """Singleton that manages one simulation at a time."""

    def __init__(self, output_dir="data/experiments"):
        self.output_dir = output_dir
        self.state = SimulationState()
        self._lock = asyncio.Lock()
        self._task: Optional[asyncio.Task] = None
        self._pause_event = asyncio.Event()
        self._stop_event = asyncio.Event()
        self._ai_engine = None  # injected after startup
        self._store = None

    def set_ai_engine(self, engine):
        self._ai_engine = engine

    def set_experiment_store(self, store):
        self._store = store

    def _persist_state(self):
        if self._store is not None:
            self._store.from_state(self.state)

    async def start(self, config: SimulationConfig) -> str:
        """Start a new simulation. Returns experiment_id."""
        async with self._lock:
            if (self.state.status in (SimStatus.RUNNING, SimStatus.PAUSED) or
                    (self._task is not None and not self._task.done())):
                raise RuntimeError("A simulation is already active. Stop it first.")

            config.validate()

            experiment_id = str(uuid.uuid4())[:8]
            self.state = SimulationState(
                status=SimStatus.RUNNING,
                experiment_id=experiment_id,
                experiment_name=config.experiment_name,
                config=config,
                total_steps=max(1, int(config.duration_s / config.dt_s)),
                start_time_utc=datetime.now(timezone.utc).isoformat(),
            )

            self._pause_event.clear()
            self._stop_event.clear()
            self._persist_state()
            self._task = asyncio.create_task(self._run_loop(config, experiment_id))
        return experiment_id

    async def pause(self):
        async with self._lock:
            if self.state.status == SimStatus.RUNNING:
                self.state.status = SimStatus.PAUSED
                self._pause_event.set()
                logger.info("Simulation paused.")

    async def resume(self):
        async with self._lock:
            if self.state.status == SimStatus.PAUSED:
                self.state.status = SimStatus.RUNNING
                self._pause_event.clear()
                logger.info("Simulation resumed.")

    async def stop(self):
        async with self._lock:
            if self.state.status in (SimStatus.RUNNING, SimStatus.PAUSED):
                self._stop_event.set()
                self._pause_event.clear()
                logger.info("Stop requested.")

    async def _run_loop(self, config: SimulationConfig, experiment_id: str):
        """Main simulation loop (runs as asyncio Task)."""
        try:
            # Build pack config
            cell = CellParameters(
                R0=config.R0_ohm,
                R1=config.R1_ohm,
                C1=config.C1_F,
                capacity_Ah=config.capacity_Ah,
            )
            pack = PackConfig(
                series=config.series,
                parallel=config.parallel,
                cell=cell,
            )
            model = BatteryModel(
                pack_config=pack,
                initial_soc=config.initial_soc_percent / 100.0,
                noise_std_v=config.noise_std_v,
                noise_std_i=config.noise_std_i,
                rng_seed=config.rng_seed,
            )

            # Build load profile
            breakpoints = (
                [tuple(bp) for bp in config.custom_breakpoints]
                if config.custom_breakpoints
                else None
            )
            profile = build_profile(
                config.load_profile,
                config.duration_s,
                config.dt_s,
                config.capacity_Ah,
                breakpoints,
            )

            # Prepare CSV logger
            import os
            csv_dir = self.output_dir
            os.makedirs(csv_dir, exist_ok=True)
            csv_path = os.path.join(csv_dir, f"{experiment_id}.csv")
            async with self._lock:
                self.state.csv_path = csv_path

            csv_logger = CsvLogger(csv_path)

            total = len(profile)

            # AI window buffer (for CNN-BiLSTM inference)
            WINDOW = getattr(self._ai_engine, "window_length", 50) or 50
            window_buf: List[List[float]] = []
            cell_temp_C: float = 25.0  # Initial ambient cell temperature [°C]
            ai_soc_filtered: Optional[float] = None  # Adaptive smoothing filter state

            for step_idx, current_A in enumerate(profile):
                # Check stop
                if self._stop_event.is_set():
                    break

                # Handle pause
                while self._pause_event.is_set():
                    await asyncio.sleep(0.1)
                    if self._stop_event.is_set():
                        break

                if self._stop_event.is_set():
                    break

                # Step battery model
                v_term, soc_frac, power_W = model.step(current_A, config.dt_s)
                soc_ref = soc_frac * 100.0

                # Dynamic thermal model (Joule heating + convective cooling)
                i_cell = current_A / max(1, config.parallel)
                q_joule = (i_cell ** 2) * config.R0_ohm
                q_cool = 0.15 * (cell_temp_C - 25.0)
                cell_temp_C += ((q_joule - q_cool) / 40.0) * config.dt_s
                cell_temp_C = float(np.clip(cell_temp_C, 20.0, 60.0))

                # Feature vector: [cell_voltage_V, current_A_nasa, temperature_C]
                # Note: NASA dataset uses negative current for discharge
                v_cell = v_term / max(1, config.series)
                i_nasa = -i_cell
                window_buf.append([v_cell, i_nasa, cell_temp_C])
                if len(window_buf) > WINDOW:
                    del window_buf[:-WINDOW]

                # AI inference with Adaptive Smoothing Filter
                ai_soc: Optional[float] = None
                soc_err: Optional[float] = None

                if self._ai_engine and self._ai_engine.is_ready:
                    # Pad initial steps so prediction starts immediately from t = 0
                    if len(window_buf) < WINDOW:
                        pad_count = WINDOW - len(window_buf)
                        padded = [window_buf[0]] * pad_count + window_buf
                        features = np.array(padded, dtype=np.float32)
                    else:
                        features = np.array(window_buf[-WINDOW:], dtype=np.float32)

                    raw_ai_soc = self._ai_engine.predict(features)
                    if raw_ai_soc is not None:
                        if ai_soc_filtered is None:
                            # Initialize filter state on first valid prediction
                            ai_soc_filtered = raw_ai_soc
                        else:
                            # Responsive exponential moving average filter (alpha = 0.25)
                            # Smooths high-frequency sensor noise without causing phase-lag / latency
                            ai_soc_filtered = 0.25 * raw_ai_soc + 0.75 * ai_soc_filtered
                            ai_soc_filtered = float(np.clip(ai_soc_filtered, 0.0, 100.0))

                        ai_soc = ai_soc_filtered
                        soc_err = ai_soc - soc_ref

                now_utc = datetime.now(timezone.utc).isoformat()
                point = MeasurementPoint(
                    timestamp_utc=now_utc,
                    elapsed_s=model.elapsed_s,
                    pack_voltage_V=round(v_term, 4),
                    current_A=round(current_A, 4),
                    power_W=round(power_W, 4),
                    reference_soc_percent=round(soc_ref, 4),
                    ai_soc_percent=round(ai_soc, 4) if ai_soc is not None else None,
                    soc_error_percent=round(soc_err, 4) if soc_err is not None else None,
                    step_index=step_idx,
                )

                await csv_logger.write_row(point)

                async with self._lock:
                    self.state.push(point)
                    self.state.completed_steps = step_idx + 1
                    self.state.progress_percent = (step_idx + 1) / total * 100.0

                # Yield control so API remains responsive
                if step_idx % 10 == 0:
                    await asyncio.sleep(0)

            # Mark completion
            async with self._lock:
                status = SimStatus.COMPLETED if not self._stop_event.is_set() else SimStatus.IDLE
                self.state.status = status
                self.state.end_time_utc = datetime.now(timezone.utc).isoformat()
                self._persist_state()
                logger.info("Simulation finished: %s", status)

        except Exception as exc:
            logger.exception("Simulation error: %s", exc)
            async with self._lock:
                self.state.status = SimStatus.ERROR
                self.state.error_message = str(exc)
                self.state.end_time_utc = datetime.now(timezone.utc).isoformat()
                self._persist_state()


# Global singleton
_runner: Optional[ExperimentRunner] = None


def get_runner() -> ExperimentRunner:
    global _runner
    if _runner is None:
        _runner = ExperimentRunner()
    return _runner
