/**
 * Dashboard Page — Main overview with metric cards and key indicators.
 */

import { useEffect, useState } from 'react'
import {
  Zap, Gauge, BatteryCharging, Activity, Clock, Play, Pause, Square
} from 'lucide-react'
import { useSimulationStatus } from '../hooks/useSimulationStatus'
import {
  startSimulation, pauseSimulation, resumeSimulation, stopSimulation,
  getModelStatus, type ModelStatus
} from '../api/client'

function MetricCard({
  label, value, unit, colorClass = '', sublabel
}: {
  label: string; value: string | number; unit: string; colorClass?: string; sublabel?: string
}) {
  return (
    <div className="metric-card">
      <div className="metric-label">{label}</div>
      <div className={`metric-value ${colorClass}`}>{value}</div>
      <div className="metric-unit">{unit}</div>
      {sublabel && <div className="metric-sublabel">{sublabel}</div>}
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const isRunning = status === 'running'
  return (
    <span className={`status-badge ${status}`}>
      <span className={`status-dot ${isRunning ? 'pulse' : ''}`} />
      {status.toUpperCase()}
    </span>
  )
}

export function Dashboard() {
  const { status, error, connected } = useSimulationStatus(1000)
  const [modelStatus, setModelStatus] = useState<ModelStatus | null>(null)
  const [launching, setLaunching] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)

  useEffect(() => {
    getModelStatus().then(r => setModelStatus(r.data)).catch(() => {})
  }, [])

  const cur = status?.current

  const perform = async (action: () => Promise<unknown>) => {
    setLaunching(true)
    setActionError(null)
    try { await action() }
    catch (e: any) {
      const detail = e?.response?.data?.detail
      setActionError(typeof detail === "string" ? detail : e?.message ?? "Request failed")
    }
    finally { setLaunching(false) }
  }

  const handleStart = () => perform(async () => {
      await startSimulation({
        experiment_name: `run_${Date.now()}`,
        duration_s: 3600,
        load_profile: 'constant_low',
        noise_std_v: 0.005,
        noise_std_i: 0.01,
        rng_seed: 42,
      })
  })

  return (
    <div className="page-content">
      {/* Header */}
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">Battery Digital Twin</h1>
          <p className="page-subtitle">
            ICR18650 · 3S1P · Nominal 11.1 V · 2 Ah — Python Simulation Mode
          </p>
        </div>
        <div className="flex gap-sm items-center">
          {!connected && (
            <span className="alert alert-error" style={{ padding: '4px 12px' }}>
              Backend offline
            </span>
          )}
          <StatusBadge status={status?.status ?? 'idle'} />
          {status?.status === 'idle' || status?.status === 'completed' || status?.status === 'error' ? (
            <button className="btn btn-success" onClick={handleStart} disabled={launching || !connected}>
              <Play size={14} />
              {launching ? 'Starting…' : 'Start Simulation'}
            </button>
          ) : status?.status === 'running' ? (
            <>
              <button className="btn btn-warning" onClick={() => perform(pauseSimulation)} disabled={launching || !connected}>
                <Pause size={14} /> Pause
              </button>
              <button className="btn btn-danger" onClick={() => perform(stopSimulation)} disabled={launching || !connected}>
                <Square size={14} /> Stop
              </button>
            </>
          ) : status?.status === 'paused' ? (
            <>
              <button className="btn btn-success" onClick={() => perform(resumeSimulation)} disabled={launching || !connected}>
                <Play size={14} /> Resume
              </button>
              <button className="btn btn-danger" onClick={() => stopSimulation()}>
                <Square size={14} /> Stop
              </button>
            </>
          ) : null}
        </div>
      </div>

      {(actionError || (!connected && error)) && (
        <div className="alert alert-error mt-md" role="alert">{actionError || error}</div>
      )}

      {/* Error banner */}
      {status?.error_message && (
        <div className="alert alert-error mt-md">
          <Activity size={14} />
          {status.error_message}
        </div>
      )}

      {/* Progress */}
      {status?.status === 'running' && (
        <div className="card mt-md" style={{ padding: '12px 20px' }}>
          <div className="flex items-center justify-between gap-md">
            <span className="metric-label">Progress</span>
            <span className="mono" style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
              {status.completed_steps} / {status.total_steps} steps
              ({status.progress_percent.toFixed(1)}%)
            </span>
          </div>
          <div className="progress-bar-track mt-md">
            <div className="progress-bar-fill" style={{ width: `${status.progress_percent}%` }} />
          </div>
        </div>
      )}

      {/* Primary metrics */}
      <div className="mt-lg">
        <div className="metrics-grid">
          <MetricCard
            label="Pack Voltage"
            value={cur ? cur.pack_voltage_V.toFixed(3) : '—'}
            unit="V"
            colorClass="accent-blue"
            sublabel="3S1P terminal"
          />
          <MetricCard
            label="Current"
            value={cur ? cur.current_A.toFixed(3) : '—'}
            unit="A"
            colorClass="accent-orange"
            sublabel="+ve = discharge"
          />
          <MetricCard
            label="Power"
            value={cur ? cur.power_W.toFixed(2) : '—'}
            unit="W"
            colorClass="accent-purple"
            sublabel="instantaneous"
          />
          <MetricCard
            label="Reference SOC"
            value={cur ? cur.reference_soc_percent.toFixed(1) : '—'}
            unit="%"
            colorClass="accent-green"
            sublabel="Coulomb counting"
          />
          <MetricCard
            label="AI SOC"
            value={cur?.ai_soc_percent != null ? cur.ai_soc_percent.toFixed(1) : '—'}
            unit="%"
            colorClass="accent-cyan"
            sublabel={modelStatus?.is_ready ? 'CNN active' : 'Model not loaded'}
          />
          <MetricCard
            label="SOC Error"
            value={cur?.soc_error_percent != null ? cur.soc_error_percent.toFixed(2) : '—'}
            unit="pp"
            colorClass={
              cur?.soc_error_percent != null && Math.abs(cur.soc_error_percent) > 5
                ? 'accent-orange'
                : ''
            }
            sublabel="AI − Reference"
          />
          <MetricCard
            label="Elapsed"
            value={cur ? formatTime(cur.elapsed_s) : '0:00:00'}
            unit=""
            sublabel="simulation time"
          />
          <MetricCard
            label="Capacity"
            value={status?.config?.capacity_Ah?.toFixed(1) ?? '2.0'}
            unit="Ah"
            sublabel="nominal (3S1P)"
          />
        </div>
      </div>

      {/* Info row */}
      <div className="grid-2 mt-lg">
        {/* Simulation info */}
        <div className="card">
          <div className="card-header">
            <span className="card-title">Simulation Info</span>
            <Gauge size={16} color="var(--text-muted)" />
          </div>
          <table className="data-table">
            <tbody>
              <InfoRow label="Source" value="Python Simulation (ECM)" />
              <InfoRow label="Data" value="SYNTHETIC — not physical measurements" warn />
              <InfoRow label="Experiment" value={status?.experiment_name || '—'} />
              <InfoRow label="Experiment ID" value={status?.experiment_id || '—'} mono />
              <InfoRow label="Load Profile" value={status?.config?.load_profile || '—'} />
              <InfoRow label="Series / Parallel" value={`${status?.config?.series ?? 3}S${status?.config?.parallel ?? 1}P`} />
              <InfoRow label="dt" value={status?.config?.dt_s ? `${status.config.dt_s} s` : '—'} />
              <InfoRow label="CSV Logging" value={status?.csv_path ? '✓ Active' : '—'} />
            </tbody>
          </table>
        </div>

        {/* Model info */}
        <div className="card">
          <div className="card-header">
            <span className="card-title">AI Model</span>
            <BatteryCharging size={16} color="var(--text-muted)" />
          </div>
          <table className="data-table">
            <tbody>
              <InfoRow label="TensorFlow" value={modelStatus?.tf_available ? '✓ Available' : '✗ Not installed'} />
              <InfoRow label="Model file" value={modelStatus?.model_file_exists ? '✓ Found' : '✗ Missing'} />
              <InfoRow label="Scaler file" value={modelStatus?.scaler_file_exists ? '✓ Found' : '✗ Missing'} />
              <InfoRow label="Inference" value={modelStatus?.is_ready ? '✓ ENABLED' : '✗ DISABLED'} />
              <InfoRow label="Features" value={modelStatus?.n_features != null ? String(modelStatus.n_features) : '—'} />
              <InfoRow label="Window" value={modelStatus?.window_length != null ? `${modelStatus.window_length} steps` : '—'} />
              <InfoRow label="Output scale" value={modelStatus?.output_scale ?? '—'} />
            </tbody>
          </table>
          {modelStatus?.error_message && (
            <div className="alert alert-warning mt-md" style={{ fontSize: '0.75rem' }}>
              {modelStatus.error_message}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

function InfoRow({
  label, value, warn = false, mono = false
}: {
  label: string; value: string; warn?: boolean; mono?: boolean
}) {
  return (
    <tr>
      <td style={{ width: '40%', color: 'var(--text-muted)', fontSize: '0.8125rem' }}>{label}</td>
      <td style={{
        fontSize: '0.8125rem',
        fontFamily: mono ? 'var(--font-mono)' : undefined,
        color: warn ? 'var(--accent-yellow)' : undefined,
      }}>{value}</td>
    </tr>
  )
}

function formatTime(secs: number): string {
  const h = Math.floor(secs / 3600)
  const m = Math.floor((secs % 3600) / 60)
  const s = Math.floor(secs % 60)
  return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}
