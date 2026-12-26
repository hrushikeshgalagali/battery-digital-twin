"""
Diagnostics API Routes
=======================
GET /api/diagnostics/health   — full system health check
GET /api/diagnostics/log      — recent event log
"""

from __future__ import annotations

import os
import platform
import sys
from datetime import datetime, timezone

from fastapi import APIRouter, Request

router = APIRouter()

_event_log: list[dict] = []
MAX_LOG = 200


def log_event(level: str, message: str):
    _event_log.append({
        "time": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "message": message,
    })
    if len(_event_log) > MAX_LOG:
        _event_log.pop(0)


@router.get("/health")
async def health_check(request: Request):
    loader = request.app.state.model_loader
    from app.simulation.experiment_runner import get_runner
    runner = get_runner()

    # Check directories
    dirs = {
        "data/experiments": os.path.exists("data/experiments") or os.path.exists("../data/experiments"),
        "models": os.path.exists("models") or os.path.exists("../models"),
        "matlab": os.path.exists("matlab") or os.path.exists("../matlab"),
    }

    return {
        "backend": "ok",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": sys.version,
        "platform": platform.platform(),
        "simulation_engine": {
            "status": runner.state.status.value,
            "experiment_id": runner.state.experiment_id or None,
        },
        "ai_engine": {
            "ready": loader.is_ready,
            "tf_available": loader.tf_available,
            "error": loader.error_message,
        },
        "directories": dirs,
        "data_source": "python_simulation",
        "hardware_mode": "disabled",
    }


@router.get("/log")
async def get_log():
    return {"events": list(reversed(_event_log[-50:]))}
