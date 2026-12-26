"""
Battery Digital Twin — FastAPI Backend Entry Point
==================================================
Starts the FastAPI application, configures CORS, mounts routes,
and performs startup checks (model files, output directories).
"""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import simulation, experiments, ai_model, validation, matlab, diagnostics, data
from app.ai.model_loader import ModelLoader
from app.storage.experiment_store import ExperimentStore

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("battery_twin")

# ── Global singletons (shared across requests) ────────────────────────────────
model_loader = ModelLoader()
experiment_store = ExperimentStore()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run startup and shutdown tasks."""
    logger.info("Battery Digital Twin backend starting …")

    # Ensure output directories exist
    for d in ["data/experiments", "data/example_inputs", "models"]:
        os.makedirs(d, exist_ok=True)

    # Attempt to load AI model
    model_loader.try_load()
    from app.simulation.experiment_runner import get_runner
    get_runner().set_ai_engine(model_loader)
    get_runner().set_experiment_store(experiment_store)

    # Expose singletons via app state
    app.state.model_loader = model_loader
    app.state.experiment_store = experiment_store

    logger.info("Startup complete.")
    yield
    logger.info("Battery Digital Twin backend shutting down.")


# ── Application ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="Battery Digital Twin API",
    description=(
        "AI-Based Battery Digital Twin for Real-Time Monitoring and "
        "State-of-Charge Estimation. ICR18650 3S1P Li-ion pack."
    ),
    version="1.0.0",
    lifespan=lifespan,
)
app.state.model_loader = model_loader
app.state.experiment_store = experiment_store

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Route registration ─────────────────────────────────────────────────────────
app.include_router(simulation.router, prefix="/api/simulation", tags=["Simulation"])
app.include_router(experiments.router, prefix="/api/experiments", tags=["Experiments"])
app.include_router(ai_model.router, prefix="/api/model", tags=["AI Model"])
app.include_router(validation.router, prefix="/api/validation", tags=["Validation"])
app.include_router(matlab.router, prefix="/api/matlab", tags=["MATLAB"])
app.include_router(diagnostics.router, prefix="/api/diagnostics", tags=["Diagnostics"])
app.include_router(data.router, prefix="/api/data", tags=["Data"])


@app.get("/api/health", tags=["Health"])
async def health():
    return {"status": "ok", "version": "1.0.0"}


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.error("Unhandled exception: %s", exc, exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
