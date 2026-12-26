"""
Data API Routes
===============
POST /api/data/upload     — upload external CSV for analysis
GET  /api/data/files      — list available data files
"""

from __future__ import annotations

import os

import pandas as pd
from fastapi import APIRouter, File, HTTPException, UploadFile

router = APIRouter()

DATA_DIR = "data/experiments"


@router.post("/upload")
async def upload_csv(file: UploadFile = File(...)):
    if not file.filename or not file.filename.endswith(".csv") or "/" in file.filename or chr(92) in file.filename:
        raise HTTPException(status_code=400, detail="Only CSV files accepted.")
    os.makedirs(DATA_DIR, exist_ok=True)
    dest = os.path.join(DATA_DIR, f"upload_{file.filename}")
    content = await file.read(10 * 1024 * 1024 + 1)
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="CSV exceeds 10 MiB")
    with open(dest, "wb") as f:
        f.write(content)
    try:
        df = pd.read_csv(pd.io.common.BytesIO(content))
        n_rows = len(df)
        columns = list(df.columns)
    except Exception:
        n_rows = -1
        columns = []
    return {"saved": dest, "n_rows": n_rows, "columns": columns}


@router.get("/files")
async def list_files():
    os.makedirs(DATA_DIR, exist_ok=True)
    files = [
        f for f in os.listdir(DATA_DIR) if f.endswith(".csv")
    ]
    return {"files": files, "directory": DATA_DIR}
