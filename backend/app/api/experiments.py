"""
Experiments API Routes
======================
GET    /api/experiments/
GET    /api/experiments/{id}
DELETE /api/experiments/{id}
GET    /api/experiments/{id}/download
POST   /api/experiments/{id}/notes
GET    /api/experiments/compare
"""

from __future__ import annotations

import os

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.simulation.experiment_runner import get_runner, SimStatus
from app.storage.experiment_store import ExperimentStore

router = APIRouter()


def _store(request: Request) -> ExperimentStore:
    return request.app.state.experiment_store


@router.get("/")
async def list_experiments(request: Request):
    store: ExperimentStore = _store(request)
    # Sync runner state into store
    runner = get_runner()
    if runner.state.experiment_id and runner.state.status in (SimStatus.RUNNING, SimStatus.PAUSED):
        store.from_state(runner.state)
    records = store.list_all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "status": r.status,
            "start_time_utc": r.start_time_utc,
            "end_time_utc": r.end_time_utc,
            "csv_path": r.csv_path,
            "notes": r.notes,
        }
        for r in records
    ]


@router.get("/{experiment_id}")
async def get_experiment(experiment_id: str, request: Request):
    store: ExperimentStore = _store(request)
    rec = store.get(experiment_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return {
        "id": rec.id,
        "name": rec.name,
        "status": rec.status,
        "start_time_utc": rec.start_time_utc,
        "end_time_utc": rec.end_time_utc,
        "csv_path": rec.csv_path,
        "config": rec.config,
        "notes": rec.notes,
    }


@router.delete("/{experiment_id}")
async def delete_experiment(experiment_id: str, request: Request):
    store: ExperimentStore = _store(request)
    deleted = store.delete(experiment_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return {"deleted": experiment_id}


@router.get("/{experiment_id}/download")
async def download_csv(experiment_id: str, request: Request):
    store: ExperimentStore = _store(request)
    rec = store.get(experiment_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Experiment not found")
    if not rec.csv_path or not os.path.exists(rec.csv_path):
        raise HTTPException(status_code=404, detail="CSV file not found")
    return FileResponse(
        path=rec.csv_path,
        media_type="text/csv",
        filename=f"{experiment_id}_{rec.name}.csv",
    )


class NotesRequest(BaseModel):
    notes: str


@router.post("/{experiment_id}/notes")
async def update_notes(experiment_id: str, body: NotesRequest, request: Request):
    store: ExperimentStore = _store(request)
    rec = store.get(experiment_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Experiment not found")
    rec.notes = body.notes
    store.upsert(rec)
    return {"ok": True}
