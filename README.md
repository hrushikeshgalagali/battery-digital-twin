# Battery Digital Twin | SoC estimation
**Academic group project · 3S1P lithium-ion pack · CNN–BiLSTM · FastAPI · React**

[![Verification](https://github.com/hrushikeshgalagali/battery-digital-twin/actions/workflows/ci.yml/badge.svg)](https://github.com/hrushikeshgalagali/battery-digital-twin/actions/workflows/ci.yml)

This repository preserves an existing academic team project with a simulation-based battery twin, a trained SoC neural network, MATLAB CSV exchange, a REST API, and a React monitoring interface. Specific team-member names and contribution breakdown are not included in this public revision.

## Architecture
```mermaid
flowchart LR
 A[Load profile] --> B[Equivalent circuit / RC model]
 B --> C[Simulated voltage, current, temperature]
 B --> D[Coulomb-counted reference SoC]
 C --> E[50 x 3 input window]
 E --> F[StandardScaler]
 F --> G[CNN-BiLSTM]
 G --> H[Smoothed SoC estimate]
 D --> I[Validation and CSV]
 H --> I
 I --> J[FastAPI and React dashboard]
```
The saved ELU model has two Conv1D blocks (128 then 256 filters, two convolutions per block with batch normalization and max pooling), bidirectional LSTMs (128 then 64 units), dense layers (256, 128, 1). Dropout layers are present in the saved Keras architecture; this inference path does not use Monte Carlo dropout or attention. Inputs: cell voltage (V), cell current with discharge negative (A), temperature (°C). The output is a fraction converted to percent.

## Reproduce offline
Python 3.12 used for validation. From the repo root:
```sh
cd backend
python -m venv .venv
# activate the environment, then:
pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 python -m tools.verify
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open http://localhost:8000/docs. In a separate terminal use `cd frontend; npm install; npm run build; npm run dev` and open http://localhost:5173. TypeScript and Vite production build passed on [GitHub Actions](https://github.com/hrushikeshgalagali/battery-digital-twin/actions/runs/51906559159), alongside the full backend verification script.
 
## Independently executed results
| Check | Result |
|---|---|
| Saved NumPy weight loading | passed |
| 50-step constant windows at 3.3 / 3.8 / 4.1 V, -1 A, 27°C | 8.80 / 74.12 / 92.46% estimated SoC |
| 150-second pulsed load, simulated reference | MAE 1.782246 percentage points; RMSE 2.135217 percentage points; R² -6.076238 |
| Keras vs NumPy raw inference (9 synthetic windows) | max absolute difference 0.0000178814 percentage points; [CI passed](https://github.com/hrushikeshgalagali/battery-digital-twin/actions/runs/51907241241) |
| Frontend production build | passed (GitHub Actions) |
| API smoke checks | 6 HTTP 200 responses; missing experiment HTTP 404 |
| Coulomb counting 100-step check | passed |
 
![Newly generated trace](evidence/fresh_simulation.png)

Raw trace: [fresh_simulation.csv](evidence/fresh_simulation.csv).

These are internal simulation results, not experimental measurement accuracy. R² is negative on the narrow reference range, indicating error larger than a constant reference-mean predictor. Archived logs are withheld pending redistribution clearance; no experimental physical validation is claimed.

## API and dashboard regression verification

[CI run 51914571317](https://github.com/hrushikeshgalagali/battery-digital-twin/actions/runs/51914571317) passed the saved-model validation, five new lifecycle/API/metric tests, Keras/NumPy parity, TypeScript/Vite build and headless Chromium integration against the real local FastAPI backend. The browser executed a bounded three-step simulation with the saved model and opened its validation results. It also checked the UI response to an intentionally rejected request. Dashboard and validation screenshots, simulated CSV/plot and logs are retained in the `battery-regression-evidence` artifact.

```sh
cd backend
OPENBLAS_NUM_THREADS=1 python -m tools.verify_api
```

Changes: profile preview retains actual timestamps and is capped at 500 points; malformed request bounds/custom profiles are rejected; paused runs cannot be overwritten; CSV filenames are generated from experiment IDs; completed records persist without a list request and preserve notes; deleting an index entry does not resurrect it or remove the original CSV. The inference window remains bounded, the frontend serializes status polling and surfaces command failures. Undefined R² for an imperfect constant reference is returned as JSON null rather than NaN. This is local engineering validation, not hardware verification or a production-secure multiuser service.

## Optional model parity check
From `backend`, install `tensorflow-cpu==2.20.0` in a separate environment, then run `python -m tools.verify_parity`. No retraining is performed. The comparison uses raw model outputs before clipping, with a 0.02 percentage-point tolerance.

## Repository map
- backend/app: simulation, estimation, inference, API and persistence.
- backend/models: original NPZ and Keras trained SoC weights; JSON mean/scale derived from supplied scaler.
- frontend: original React/TypeScript source.
- matlab: original scripts.
- evidence: fresh simulated outputs.
- docs: original mathematical notes and interview guide.

## Scope and limitations
No original training notebook or full NASA/XJTU training dataset was found. A SoH scaler exists but there is no executable SoH model or training pipeline in this archive. No SoH metric, transfer-learning claim, or experimental reproduction is asserted. TensorFlow inference parity was independently executed on nine synthetic windows with the original Keras artifact and NumPy weights (see [parity results](evidence/keras_numpy_parity.json)); this is not an accuracy evaluation. MATLAB and hardware testing remain unverified. The supplied SoC model and scaler artifacts are preserved here; NumPy loader supports the actual saved array weights. This is a research demonstration, not safety-certified battery firmware. Do not connect to a real pack based on this simulation.

## Changes and attribution
Original academic project by the project team; AI-assisted repository organization, numeric scaler export, NPZ model loading, CSV logger dependency simplification, input validation, and reproducibility checks added in this revision. Team permission to publish code/models confirmed. Dataset redistribution rights and exact team attribution remain to be verified; archived data and third-party materials should be excluded from any public push until verified. No blanket open-source license applied to the group code.
