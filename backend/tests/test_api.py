"""
API Integration Tests
=====================
Tests the FastAPI endpoints using TestClient (no live server needed).
Run with: cd backend && pytest tests/ -v
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_diagnostics_health():
    r = client.get("/api/diagnostics/health")
    assert r.status_code == 200
    data = r.json()
    assert "backend" in data
    assert data["backend"] == "ok"
    assert "simulation_engine" in data
    assert "ai_engine" in data


def test_simulation_status_idle():
    r = client.get("/api/simulation/status")
    assert r.status_code == 200
    data = r.json()
    assert "status" in data


def test_simulation_profiles_list():
    r = client.get("/api/simulation/profiles")
    assert r.status_code == 200
    data = r.json()
    assert "profiles" in data
    assert "constant_low" in data["profiles"]
    assert "custom" in data["profiles"]


def test_profile_preview():
    r = client.get("/api/simulation/profile/constant_low?duration_s=600&dt_s=10&capacity_Ah=2.0")
    assert r.status_code == 200
    data = r.json()
    assert data["profile_name"] == "constant_low"
    assert "data" in data
    assert len(data["data"]) > 0


def test_invalid_profile_preview():
    r = client.get("/api/simulation/profile/nonexistent_profile")
    assert r.status_code == 400


def test_model_status():
    r = client.get("/api/model/status")
    assert r.status_code == 200
    data = r.json()
    assert "is_ready" in data
    assert "tf_available" in data
    assert "model_file_exists" in data


def test_matlab_status():
    r = client.get("/api/matlab/status")
    assert r.status_code == 200
    data = r.json()
    assert "matlab_available" in data
    assert "integration_mode" in data


def test_experiments_list():
    r = client.get("/api/experiments/")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_experiment_not_found():
    r = client.get("/api/experiments/nonexistent-id")
    assert r.status_code == 404


def test_simulation_invalid_config():
    """Sending a simulation with invalid capacity should return 400."""
    r = client.post("/api/simulation/start", json={
        "experiment_name": "bad_test",
        "capacity_Ah": -1.0,  # invalid
    })
    # Either 400 (validation error) or 422 (Pydantic)
    assert r.status_code in (400, 422)


def test_simulation_start_and_stop():
    """Start a very short simulation and verify it registers as running."""
    r = client.post("/api/simulation/start", json={
        "experiment_name": "api_test",
        "capacity_Ah": 2.0,
        "initial_soc_percent": 100.0,
        "duration_s": 5.0,
        "dt_s": 1.0,
        "load_profile": "constant_low",
        "noise_std_v": 0.0,
        "noise_std_i": 0.0,
        "rng_seed": 123,
    })
    assert r.status_code == 200
    data = r.json()
    assert "experiment_id" in data

    # Stop it
    r2 = client.post("/api/simulation/stop")
    assert r2.status_code == 200


def test_data_files_list():
    r = client.get("/api/data/files")
    assert r.status_code == 200
    assert "files" in r.json()


def test_validation_nonexistent_experiment():
    r = client.post("/api/validation/analyze", json={"experiment_id": "does-not-exist"})
    assert r.status_code == 404
