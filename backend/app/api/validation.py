"""
Validation API Routes
=====================
POST /api/validation/analyze      — compute metrics from experiment CSV
POST /api/validation/compare      — compare two experiments
"""

from __future__ import annotations

import os
from typing import List, Optional

import pandas as pd
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.validation.metrics import compute_metrics
from app.storage.experiment_store import ExperimentStore

router = APIRouter()


def _store(request: Request) -> ExperimentStore:
    return request.app.state.experiment_store


class AnalyzeRequest(BaseModel):
    experiment_id: str


@router.post("/analyze")
async def analyze_experiment(req: AnalyzeRequest, request: Request):
    store: ExperimentStore = _store(request)
    rec = store.get(req.experiment_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Experiment not found")
    if not rec.csv_path or not os.path.exists(rec.csv_path):
        raise HTTPException(status_code=404, detail="CSV not found")

    df = pd.read_csv(rec.csv_path)
    result = {"experiment_id": req.experiment_id, "n_samples": len(df)}

    # AI SOC vs Reference SOC — only if AI column exists and has values
    if "ai_soc_percent" in df.columns and "reference_soc_percent" in df.columns:
        df_ai = df.dropna(subset=["ai_soc_percent"])
        if len(df_ai) > 1:
            try:
                metrics = compute_metrics(
                    y_true=df_ai["reference_soc_percent"].tolist(),
                    y_pred=df_ai["ai_soc_percent"].tolist(),
                    label="AI SOC vs Reference SOC",
                    unit="%",
                )
                result["ai_vs_reference"] = metrics
                result["ai_note"] = (
                    "AI SOC compared to simulated reference SOC. "
                    "Both are model-based. These metrics measure internal consistency, "
                    "not accuracy against physical ground truth."
                )
            except Exception as exc:
                result["ai_vs_reference"] = {"error": str(exc)}
        else:
            result["ai_vs_reference"] = {
                "note": "Insufficient AI SOC data (model may be disabled or window not reached)."
            }
    else:
        result["ai_vs_reference"] = {
            "note": "AI SOC column not present. Running in reference-SOC-only mode."
        }

    # Voltage and current statistics
    for col, label, unit in [
        ("pack_voltage_V", "Pack Voltage", "V"),
        ("current_A", "Current", "A"),
        ("reference_soc_percent", "Reference SOC", "%"),
    ]:
        if col in df.columns:
            result[f"{col}_stats"] = {
                "min": round(float(df[col].min()), 4),
                "max": round(float(df[col].max()), 4),
                "mean": round(float(df[col].mean()), 4),
                "std": round(float(df[col].std()), 4),
            }

    return result


class CompareRequest(BaseModel):
    experiment_id_a: str
    experiment_id_b: str


@router.post("/compare")
async def compare_experiments(req: CompareRequest, request: Request):
    store: ExperimentStore = _store(request)
    results = {}
    for eid in [req.experiment_id_a, req.experiment_id_b]:
        rec = store.get(eid)
        if not rec:
            raise HTTPException(status_code=404, detail=f"Experiment {eid} not found")
        if not rec.csv_path or not os.path.exists(rec.csv_path):
            raise HTTPException(status_code=404, detail=f"CSV not found for {eid}")
        df = pd.read_csv(rec.csv_path)
        results[eid] = {
            "name": rec.name,
            "n_samples": len(df),
            "soc_range": [
                round(float(df["reference_soc_percent"].min()), 2),
                round(float(df["reference_soc_percent"].max()), 2),
            ],
            "voltage_range": [
                round(float(df["pack_voltage_V"].min()), 4),
                round(float(df["pack_voltage_V"].max()), 4),
            ],
            "current_mean": round(float(df["current_A"].mean()), 4),
        }
    return {
        "comparison": results,
        "note": "Statistical summary only. See individual experiment CSVs for full data.",
    }
