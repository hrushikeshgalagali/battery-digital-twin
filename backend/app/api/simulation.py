"""
Simulation API Routes
=====================
POST /api/simulation/start
POST /api/simulation/pause
POST /api/simulation/resume
POST /api/simulation/stop
GET  /api/simulation/status
GET  /api/simulation/measurements
GET  /api/simulation/profile/{profile_name}
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.simulation.experiment_runner import (
    ExperimentRunner,
    SimulationConfig,
    SimStatus,
    get_runner,
)
from app.simulation.load_profile import build_profile, PROFILE_BUILDERS

router = APIRouter()


def _runner(request: Request) -> ExperimentRunner:
    return get_runner()


# ── Request/Response models ────────────────────────────────────────────────────

class StartRequest(BaseModel):
    experiment_name: str = Field("experiment", min_length=1, max_length=80)
    series: int = Field(3, ge=1, le=10)
    parallel: int = Field(1, ge=1, le=10)
    capacity_Ah: float = Field(2.0, gt=0, le=100)
    initial_soc_percent: float = Field(100.0, ge=0, le=100)
    duration_s: float = Field(3600.0, gt=0, le=86400)
    dt_s: float = Field(1.0, gt=0.1, le=60)
    load_profile: str = Field("constant_low")
    custom_breakpoints: Optional[List[List[float]]] = None
    noise_std_v: float = Field(0.005, ge=0)
    noise_std_i: float = Field(0.010, ge=0)
    rng_seed: Optional[int] = 42
    R0_ohm: float = Field(0.075, gt=0)
    R1_ohm: float = Field(0.015, gt=0)
    C1_F: float = Field(2500.0, gt=0)


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.post("/start")
async def start_simulation(req: StartRequest, runner: ExperimentRunner = Depends(_runner)):
    """Start a new simulation experiment."""
    config = SimulationConfig(**req.model_dump())
    try:
        exp_id = await runner.start(config)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"experiment_id": exp_id, "status": "running"}


@router.post("/pause")
async def pause_simulation(runner: ExperimentRunner = Depends(_runner)):
    await runner.pause()
    return {"status": runner.state.status.value}


@router.post("/resume")
async def resume_simulation(runner: ExperimentRunner = Depends(_runner)):
    await runner.resume()
    return {"status": runner.state.status.value}


@router.post("/stop")
async def stop_simulation(runner: ExperimentRunner = Depends(_runner)):
    await runner.stop()
    return {"status": "stop_requested"}


@router.get("/status")
async def get_status(runner: ExperimentRunner = Depends(_runner)):
    s = runner.state
    current = None
    if s.current:
        current = s.current.__dict__
    return {
        "status": s.status.value,
        "experiment_id": s.experiment_id,
        "experiment_name": s.experiment_name,
        "progress_percent": round(s.progress_percent, 2),
        "completed_steps": s.completed_steps,
        "total_steps": s.total_steps,
        "start_time_utc": s.start_time_utc,
        "end_time_utc": s.end_time_utc,
        "error_message": s.error_message,
        "csv_path": s.csv_path,
        "current": current,
    }


@router.get("/measurements")
async def get_measurements(
    n: int = 200,
    runner: ExperimentRunner = Depends(_runner),
):
    """Return the last n measurement points."""
    history = runner.state.history[-n:]
    return [p.__dict__ for p in history]


@router.get("/profile/{profile_name}")
async def preview_profile(
    profile_name: str,
    duration_s: float = 3600.0,
    dt_s: float = 10.0,
    capacity_Ah: float = 2.0,
):
    """Return a preview of the specified load profile (downsampled)."""
    if profile_name not in list(PROFILE_BUILDERS.keys()) + ["custom"]:
        raise HTTPException(status_code=400, detail=f"Unknown profile: {profile_name}")
    if profile_name == "custom":
        raise HTTPException(status_code=400, detail="Use /start with custom_breakpoints for custom profiles.")
    profile = build_profile(profile_name, duration_s, dt_s, capacity_Ah)
    # Downsample to max 500 points for preview
    step = max(1, len(profile) // 500)
    data = [
        {"time_s": i * dt_s, "current_A": v}
        for i, v in enumerate(profile[::step])
    ]
    return {"profile_name": profile_name, "n_samples": len(data), "data": data}


@router.get("/profiles")
async def list_profiles():
    return {"profiles": list(PROFILE_BUILDERS.keys()) + ["custom"]}
