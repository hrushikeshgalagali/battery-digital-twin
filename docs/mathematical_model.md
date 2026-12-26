# Mathematical Model Documentation

## Battery Equivalent-Circuit Model (ECM)

### Model Topology

The simulation uses a first-order Thévenin ECM per cell, scaled to pack level.

```
     R0           R1
+---/\/\/---+---/\/\/---+
|           |           |
Vocv(SOC)   C1          |
|           |           |
+-----------+-----------+--- V_terminal
```

### Equations

**Open-Circuit Voltage (OCV)**

OCV–SOC polynomial model (single cell, illustrative):

```
V_OCV(SOC) = 3.0 + 0.5s + 1.8s² − 2.5s³ + 1.2s⁴
```

where s = SOC ∈ [0, 1].
- SOC = 1.0 → V_OCV ≈ 4.1 V (full)
- SOC = 0.0 → V_OCV = 3.0 V (cut-off)

**Terminal Voltage**

```
V_terminal = V_OCV(SOC) × N_s − I × R0_pack − V_RC
```

where N_s = number of series cells = 3.

**RC Network (exact ZOH, constant current over dt)**

```
V_RC(k+1) = V_RC(k) × exp(−dt/τ₁) + I × R1 × (1 − exp(−dt/τ₁))
```

where τ₁ = R1 × C1.

**Pack ECM Parameters (3S1P)**

```
R0_pack = R0_cell × N_s / N_p = 3 × R0_cell
R1_pack = R1_cell × N_s / N_p = 3 × R1_cell
C1_pack = C1_cell × N_p / N_s = C1_cell / 3
```

**Coulomb Counting SOC Update**

Sign convention: I > 0 = discharge, I < 0 = charge.

```
SOC(k+1) = SOC(k) − [I(k) × dt / 3600] / Q_pack
```

SOC is clamped to [0, 1] at each step.

### Default Parameters (Illustrative)

| Parameter | Symbol | Value | Unit | Source |
|-----------|--------|-------|------|--------|
| Series resistance | R0 | 0.075 | Ω | Literature typical |
| RC resistance | R1 | 0.015 | Ω | Literature typical |
| RC capacitance | C1 | 2500 | F | Literature typical |
| Time constant τ₁ | R1·C1 | 37.5 | s | Derived |
| Cell capacity | Q | 2.0 | Ah | Assumed (test required) |

> **IMPORTANT:** These parameters are illustrative representative values for a generic ICR18650 cell.
> For engineering accuracy, replace with values from HPPC (Hybrid Pulse Power Characterisation) tests
> on your specific cells.

### Pack Configuration (3S1P)

| Parameter | Value |
|-----------|-------|
| Cells | 3 series × 1 parallel |
| V_nominal | 11.1 V (3 × 3.7 V) |
| V_max | 12.6 V (3 × 4.2 V) |
| V_min | 9.0 V (3 × 3.0 V) |
| Q_nominal | 2.0 Ah |

## SOC Estimation

### Coulomb Counting (Reference)

Used as the ground-truth SOC within the simulation:

```
SOC_ref(k+1) = SOC_ref(k) − [I × dt / 3600] / Q × 100   [%]
```

Limitations:
- Error accumulates over time
- Sensitive to initial SOC accuracy
- Assumes known Q (capacity)
- Does not account for temperature effects on capacity

### CNN Inference (Optional)

When a compatible model is loaded:
- Input: sliding window of (window_length, n_features) samples
- Features: [cell_voltage_V, current_A] (2-feature mode)
- Output: SOC estimate [0–1 or 0–100, auto-detected]
- Scaler applied before inference

## Validation Metrics

```
MAE  = (1/N) × Σ|y_pred − y_true|
RMSE = √[(1/N) × Σ(y_pred − y_true)²]
R²   = 1 − SS_res / SS_tot
```

**Validation scope note:**
Within the simulation, "ground truth" SOC is the Coulomb-counting state of the battery model itself.
This is an internal consistency metric. Hardware validation against an independent reference
instrument is required to claim physical accuracy.
