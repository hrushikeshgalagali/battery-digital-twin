/**
 * Simulation Configuration Page
 */

import { useState } from 'react'
import { Play } from 'lucide-react'
import { startSimulation } from '../api/client'

const DEFAULT_CONFIG = {
  experiment_name: 'discharge_run',
  series: 3,
  parallel: 1,
  capacity_Ah: 2.0,
  initial_soc_percent: 100.0,
  duration_s: 3600,
  dt_s: 1.0,
  load_profile: 'constant_low',
  noise_std_v: 0.005,
  noise_std_i: 0.010,
  rng_seed: 42,
  R0_ohm: 0.075,
  R1_ohm: 0.015,
  C1_F: 2500.0,
}

function FormField({
  label, name, value, onChange, type = 'number', hint, min, max, step
}: {
  label: string; name: string; value: any; onChange: (name: string, val: any) => void
  type?: string; hint?: string; min?: number; max?: number; step?: number
}) {
  return (
    <div className="form-group">
      <label className="form-label" htmlFor={`field-${name}`}>{label}</label>
      <input
        id={`field-${name}`}
        className="form-input"
        type={type}
        name={name}
        value={value}
        min={min}
        max={max}
        step={step}
        onChange={e => onChange(name, type === 'number' ? parseFloat(e.target.value) : e.target.value)}
      />
      {hint && <span className="form-hint">{hint}</span>}
    </div>
  )
}

export function SimConfig() {
  const [config, setConfig] = useState(DEFAULT_CONFIG)
  const [status, setStatus] = useState<'idle' | 'launching' | 'error'>('idle')
  const [error, setError] = useState<string | null>(null)
  const [launched, setLaunched] = useState<string | null>(null)

  const update = (name: string, val: any) =>
    setConfig(c => ({ ...c, [name]: val }))

  const handleStart = async () => {
    setStatus('launching')
    setError(null)
    try {
      const res = await startSimulation(config)
      setLaunched(res.data.experiment_id)
      setStatus('idle')
    } catch (e: any) {
      setError(e?.response?.data?.detail ?? e.message)
      setStatus('error')
    }
  }

  const nominalV = (config.series * 3.7).toFixed(1)
  const maxV = (config.series * 4.2).toFixed(1)
  const totalCap = (config.capacity_Ah * config.parallel).toFixed(1)

  return (
    <div className="page-content">
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">Simulation Configuration</h1>
          <p className="page-subtitle">Configure parameters for the Python ECM battery simulation</p>
        </div>
        <button
          className="btn btn-success"
          onClick={handleStart}
          disabled={status === 'launching'}
          id="btn-start-simulation"
        >
          <Play size={14} />
          {status === 'launching' ? 'Launching…' : 'Start Simulation'}
        </button>
      </div>

      {launched && (
        <div className="alert alert-success mt-md">
          Simulation started! Experiment ID: <code>{launched}</code>
          — Monitor on the Dashboard.
        </div>
      )}
      {error && <div className="alert alert-error mt-md">{error}</div>}

      <div className="alert alert-info mt-md">
        Pack summary: {config.series}S{config.parallel}P · V_nom = {nominalV} V ·
        V_max = {maxV} V · Capacity = {totalCap} Ah. Parameters are for the
        equivalent-circuit model (ECM). All values are illustrative unless replaced
        with characterised cell data.
      </div>

      <div className="grid-2 mt-lg">
        {/* Experiment */}
        <div className="card">
          <div className="card-header"><span className="card-title">Experiment</span></div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <FormField label="Experiment Name" name="experiment_name" value={config.experiment_name}
              onChange={update} type="text" hint="Used in CSV filename" />
            <FormField label="Random Seed" name="rng_seed" value={config.rng_seed}
              onChange={update} type="number" hint="Set for reproducibility; blank = random" />
          </div>
        </div>

        {/* Pack */}
        <div className="card">
          <div className="card-header"><span className="card-title">Battery Pack</span></div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <FormField label="Series Cells" name="series" value={config.series}
              onChange={update} min={1} max={12} step={1} hint="3 for 3S1P" />
            <FormField label="Parallel Strings" name="parallel" value={config.parallel}
              onChange={update} min={1} max={10} step={1} hint="1 for 3S1P" />
            <FormField label="Cell Capacity (Ah)" name="capacity_Ah" value={config.capacity_Ah}
              onChange={update} min={0.1} max={50} step={0.1} hint="ICR18650 ≈ 2.0 Ah (illustrative)" />
            <FormField label="Initial SOC (%)" name="initial_soc_percent" value={config.initial_soc_percent}
              onChange={update} min={0} max={100} step={1} />
          </div>
        </div>

        {/* Simulation timing */}
        <div className="card">
          <div className="card-header"><span className="card-title">Timing</span></div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <FormField label="Duration (s)" name="duration_s" value={config.duration_s}
              onChange={update} min={60} max={86400} step={60} hint="3600 = 1 hour" />
            <FormField label="Sample Interval dt (s)" name="dt_s" value={config.dt_s}
              onChange={update} min={0.5} max={60} step={0.5} hint="1.0 s recommended" />
          </div>
        </div>

        {/* Load profile */}
        <div className="card">
          <div className="card-header"><span className="card-title">Load Profile</span></div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div className="form-group">
              <label className="form-label" htmlFor="sel-profile">Profile</label>
              <select
                id="sel-profile"
                className="form-select"
                value={config.load_profile}
                onChange={e => update('load_profile', e.target.value)}
              >
                <option value="constant_low">Constant Low (0.5 C)</option>
                <option value="constant_moderate">Constant Moderate (1.0 C)</option>
                <option value="step_load">Step Load</option>
                <option value="pulsed_load">Pulsed Load</option>
                <option value="variable_load">Variable / Sinusoidal</option>
              </select>
              <span className="form-hint">Simulated load only — not a physical motor command</span>
            </div>
          </div>
        </div>

        {/* Noise */}
        <div className="card">
          <div className="card-header"><span className="card-title">Measurement Noise</span></div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <FormField label="Voltage Noise σ (V)" name="noise_std_v" value={config.noise_std_v}
              onChange={update} min={0} max={0.5} step={0.001}
              hint="Gaussian std dev. 0 = noiseless." />
            <FormField label="Current Noise σ (A)" name="noise_std_i" value={config.noise_std_i}
              onChange={update} min={0} max={1.0} step={0.001} />
          </div>
        </div>

        {/* ECM parameters */}
        <div className="card">
          <div className="card-header"><span className="card-title">ECM Cell Parameters (Illustrative)</span></div>
          <div className="alert alert-warning" style={{ marginBottom: '12px' }}>
            These are representative values. Replace with HPPC test data for accuracy.
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <FormField label="Series Resistance R0 (Ω)" name="R0_ohm" value={config.R0_ohm}
              onChange={update} min={0.001} max={1} step={0.001} hint="Ohmic / ESR" />
            <FormField label="Polarisation Resistance R1 (Ω)" name="R1_ohm" value={config.R1_ohm}
              onChange={update} min={0.001} max={1} step={0.001} />
            <FormField label="Polarisation Capacitance C1 (F)" name="C1_F" value={config.C1_F}
              onChange={update} min={1} max={100000} step={10} />
          </div>
        </div>
      </div>
    </div>
  )
}
