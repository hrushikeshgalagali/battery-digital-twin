# MATLAB Simulation Assets

## Overview

This directory contains MATLAB scripts for the Battery Digital Twin simulation companion.
The MATLAB implementation uses the same first-order Thévenin equivalent-circuit model (ECM)
as the Python backend, enabling direct comparison.

## Requirements

- MATLAB R2024b
- No additional toolboxes required for the `.m` scripts
- Simulink + Simscape Electrical (optional) for the block-diagram model

## Files

| File | Description |
|------|-------------|
| `run_battery_simulation.m` | Main script — run this to start the simulation |

## Running the Simulation

1. Open MATLAB R2024b
2. Open the Command Window
3. Navigate to this directory:
   ```matlab
   cd('path\to\Battery Digital Twin project workspace\matlab')
   ```
4. Run the main script:
   ```matlab
   run_battery_simulation
   ```
5. The script will:
   - Simulate the configured battery pack
   - Display progress in the Command Window
   - Generate result plots
   - Save a CSV to `../data/experiments/matlab_<profile>_<timestamp>.csv`

## Configuration

Edit the `cfg` struct at the top of `run_battery_simulation.m`:

```matlab
cfg.series        = 3;           % 3S pack
cfg.parallel      = 1;           % 1P pack
cfg.capacity_Ah   = 2.0;         % cell capacity
cfg.initial_soc   = 1.0;         % 100% initial SOC
cfg.duration_s    = 3600;        % 1 hour
cfg.load_profile  = 'constant_low';  % profile name
```

## Importing into Python

1. After running the MATLAB script, note the saved CSV path
2. Open the Battery Digital Twin web dashboard
3. Go to **MATLAB Integration** page
4. Upload the CSV using the **Import CSV** form
5. Open **Validation & Analysis** to analyse the imported data

## CSV Schema

The exported CSV contains these columns:

| Column | Unit | Description |
|--------|------|-------------|
| `timestamp_utc` | ISO 8601 | Sample timestamp |
| `elapsed_s` | s | Elapsed simulation time |
| `pack_voltage_V` | V | Pack terminal voltage |
| `current_A` | A | Current (+ve = discharge) |
| `power_W` | W | Instantaneous power |
| `reference_soc_percent` | % | Coulomb-counting SOC |

## Model Notes

- Parameters are **illustrative representative values** for a generic ICR18650 cell
- Replace `R0`, `R1`, `C1` with HPPC-characterised values for your specific cells
- The OCV polynomial is a typical fit; replace with measured OCV data for accuracy
- Noise parameters match the Python defaults for fair comparison

## Known Limitations (to document in project report)

1. **No temperature model** — ECM parameters are assumed temperature-independent
2. **OCV polynomial** — illustrative; needs measured OCV–SOC characterisation
3. **Constant dt** — real hardware samples at variable intervals
4. **Initial SOC** — assumed known; in practice requires OCV relaxation or BMS SoC
5. **Capacity** — subject to actual cell testing and C-rate variation
