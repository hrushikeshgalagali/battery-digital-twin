"""
Test Suite — Battery Model, SOC Estimator, Load Profiles
=========================================================
Run with:  cd backend && pytest tests/ -v
"""

import math
import pytest
from app.simulation.battery_model import (
    BatteryModel,
    CellParameters,
    PackConfig,
    ocv_from_soc,
)
from app.simulation.load_profile import build_profile, PROFILE_BUILDERS
from app.estimation.coulomb_counter import CoulombCounter


# ── OCV model tests ──────────────────────────────────────────────────────────

def test_ocv_at_zero_soc():
    """OCV at empty cell should be ≥ 3.0 V (cut-off)."""
    v = ocv_from_soc(0.0)
    assert v >= 3.0, f"OCV at SOC=0 too low: {v}"


def test_ocv_at_full_soc():
    """OCV at full cell should be approximately 4.2 V."""
    v = ocv_from_soc(1.0)
    assert 4.0 <= v <= 4.5, f"OCV at SOC=1 out of range: {v}"


def test_ocv_monotonically_increasing():
    """OCV should increase with SOC (typical Li-ion behaviour)."""
    socs = [i / 10 for i in range(11)]
    voltages = [ocv_from_soc(s) for s in socs]
    for i in range(len(voltages) - 1):
        assert voltages[i] <= voltages[i + 1], (
            f"OCV not monotone at SOC={socs[i]:.1f}: {voltages[i]:.4f} > {voltages[i+1]:.4f}"
        )


def test_ocv_clamps_soc():
    """OCV function should handle out-of-range SOC without error."""
    assert ocv_from_soc(-0.5) == ocv_from_soc(0.0)
    assert ocv_from_soc(1.5) == ocv_from_soc(1.0)


# ── Battery model tests ───────────────────────────────────────────────────────

def test_battery_model_initial_soc():
    model = BatteryModel(initial_soc=0.8)
    assert math.isclose(model.soc, 0.8, abs_tol=1e-9)


def test_battery_model_invalid_initial_soc():
    with pytest.raises(ValueError):
        BatteryModel(initial_soc=1.5)
    with pytest.raises(ValueError):
        BatteryModel(initial_soc=-0.1)


def test_battery_model_soc_decreases_on_discharge():
    model = BatteryModel(initial_soc=1.0)
    soc_before = model.soc
    model.step(current_A=1.0, dt=60.0)  # 1 A for 60 s
    assert model.soc < soc_before, "SOC should decrease during discharge"


def test_battery_model_soc_increases_on_charge():
    model = BatteryModel(initial_soc=0.5)
    soc_before = model.soc
    model.step(current_A=-1.0, dt=60.0)  # negative = charge
    assert model.soc > soc_before, "SOC should increase during charge"


def test_battery_model_soc_clamped_at_zero():
    model = BatteryModel(initial_soc=0.0)
    _, soc, _ = model.step(current_A=10.0, dt=3600.0)  # massive discharge
    assert soc == 0.0, f"SOC should not go negative, got {soc}"


def test_battery_model_soc_clamped_at_one():
    model = BatteryModel(initial_soc=1.0)
    _, soc, _ = model.step(current_A=-10.0, dt=3600.0)  # massive charge
    assert soc == 1.0, f"SOC should not exceed 1.0, got {soc}"


def test_battery_model_voltage_within_pack_limits():
    pack = PackConfig()
    model = BatteryModel(pack_config=pack, initial_soc=0.5)
    for _ in range(100):
        v, _, _ = model.step(current_A=1.0, dt=1.0)
        assert pack.v_min <= v <= pack.v_max, (
            f"Voltage {v:.4f} V outside pack limits [{pack.v_min}, {pack.v_max}]"
        )


def test_battery_model_invalid_dt():
    model = BatteryModel()
    with pytest.raises(ValueError):
        model.step(current_A=1.0, dt=0)
    with pytest.raises(ValueError):
        model.step(current_A=1.0, dt=-1.0)


def test_battery_model_pack_voltage_three_series():
    """3S pack voltage should be approximately 3× cell voltage."""
    pack = PackConfig(series=3, parallel=1)
    model = BatteryModel(pack_config=pack, initial_soc=1.0, noise_std_v=0.0)
    v, _, _ = model.step(current_A=0.001, dt=0.01)  # near idle
    assert 3 * 3.0 <= v <= 3 * 4.2 + 0.1, f"Pack voltage {v:.3f} V unexpected for 3S"


def test_battery_model_coulomb_counting_accuracy():
    """Check SOC calculation against manual Coulomb counting."""
    cap = 2.0   # Ah
    dt = 1.0    # s
    I = 1.0     # A (discharge)
    model = BatteryModel(initial_soc=1.0, noise_std_v=0.0, noise_std_i=0.0)
    model.pack.cell.capacity_Ah = cap

    steps = 100
    for _ in range(steps):
        model.step(current_A=I, dt=dt)

    # Expected: SOC = 1 - (I * steps * dt / 3600) / cap
    expected = 1.0 - (I * steps * dt / 3600.0) / cap
    assert math.isclose(model.soc, expected, abs_tol=1e-9), (
        f"Expected SOC {expected:.6f}, got {model.soc:.6f}"
    )


def test_battery_model_reset():
    model = BatteryModel(initial_soc=1.0)
    model.step(1.0, 100.0)
    model.reset(initial_soc=0.5)
    assert math.isclose(model.soc, 0.5, abs_tol=1e-9)
    assert model.elapsed_s == 0.0
    assert model.step_count == 0


def test_battery_model_deterministic_with_seed():
    """Two models with same seed should produce identical results."""
    def run(seed):
        m = BatteryModel(initial_soc=0.8, noise_std_v=0.01, rng_seed=seed)
        return [m.step(1.0, 1.0)[0] for _ in range(20)]
    assert run(42) == run(42)
    assert run(42) != run(99)


# ── Coulomb counter tests ─────────────────────────────────────────────────────

def test_coulomb_counter_discharge():
    cc = CoulombCounter(capacity_Ah=2.0, initial_soc_percent=100.0)
    # Discharge at 1 A for 3600 s (1 Ah from 2 Ah capacity) -> SOC drops from 100% to 50%
    for _ in range(3600):
        cc.update(1.0, 1.0)
    assert math.isclose(cc.soc_percent, 50.0, abs_tol=0.01), (
        f"Expected 50% SOC, got {cc.soc_percent:.4f}%"
    )


def test_coulomb_counter_charge():
    cc = CoulombCounter(capacity_Ah=2.0, initial_soc_percent=50.0)
    # Charge at 1 A for 3600 s (1 Ah into 2 Ah capacity) -> SOC rises from 50% to 100%
    for _ in range(3600):
        cc.update(-1.0, 1.0)  # charge
    assert math.isclose(cc.soc_percent, 100.0, abs_tol=0.01), (
        f"Expected 100% SOC, got {cc.soc_percent:.4f}%"
    )


def test_coulomb_counter_clamp_lower():
    cc = CoulombCounter(capacity_Ah=2.0, initial_soc_percent=5.0)
    for _ in range(1000):
        cc.update(100.0, 1.0)  # extreme discharge
    assert cc.soc_percent == 0.0


def test_coulomb_counter_clamp_upper():
    cc = CoulombCounter(capacity_Ah=2.0, initial_soc_percent=95.0)
    for _ in range(1000):
        cc.update(-100.0, 1.0)  # extreme charge
    assert cc.soc_percent == 100.0


def test_coulomb_counter_invalid_capacity():
    with pytest.raises(ValueError):
        CoulombCounter(capacity_Ah=0.0)
    with pytest.raises(ValueError):
        CoulombCounter(capacity_Ah=-1.0)


def test_coulomb_counter_invalid_soc():
    with pytest.raises(ValueError):
        CoulombCounter(capacity_Ah=2.0, initial_soc_percent=110.0)
    with pytest.raises(ValueError):
        CoulombCounter(capacity_Ah=2.0, initial_soc_percent=-5.0)


def test_coulomb_counter_invalid_dt():
    cc = CoulombCounter(capacity_Ah=2.0)
    with pytest.raises(ValueError):
        cc.update(1.0, 0.0)
    with pytest.raises(ValueError):
        cc.update(1.0, -1.0)


def test_coulomb_counter_from_array():
    currents = [1.0] * 3600  # 1 A for 3600 s
    socs = CoulombCounter.from_current_array(currents, dt_s=1.0, capacity_Ah=2.0, initial_soc_percent=100.0)
    assert len(socs) == 3600
    assert math.isclose(socs[-1], 50.0, abs_tol=0.01)


# ── Load profile tests ────────────────────────────────────────────────────────

@pytest.mark.parametrize("name", list(PROFILE_BUILDERS.keys()))
def test_profile_length(name):
    profile = build_profile(name, duration_s=600.0, dt=1.0, capacity_Ah=2.0)
    assert len(profile) == 600, f"Profile {name}: expected 600 samples, got {len(profile)}"


@pytest.mark.parametrize("name", list(PROFILE_BUILDERS.keys()))
def test_profile_positive_currents(name):
    profile = build_profile(name, duration_s=600.0, dt=1.0, capacity_Ah=2.0)
    assert all(v >= 0 for v in profile), f"Profile {name} contains negative currents"


def test_custom_profile_interpolation():
    bp = [[0.0, 0.5], [300.0, 1.5], [600.0, 0.5]]
    profile = build_profile("custom", 600.0, 1.0, 2.0, bp)
    assert len(profile) == 600
    assert math.isclose(profile[0], 0.5, abs_tol=0.01)
    assert math.isclose(profile[599], 0.5, abs_tol=0.1)


def test_custom_profile_requires_breakpoints():
    with pytest.raises(ValueError):
        build_profile("custom", 600.0, 1.0, 2.0, None)


def test_invalid_profile_name():
    with pytest.raises(ValueError):
        build_profile("nonexistent_profile", 600.0, 1.0, 2.0)
