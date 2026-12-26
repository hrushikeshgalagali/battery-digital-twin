/**
 * Live Charts Page — Real-time plots from simulation data.
 */

import { useState } from 'react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Legend
} from 'recharts'
import { useMeasurements } from '../hooks/useMeasurements'
import { useSimulationStatus } from '../hooks/useSimulationStatus'
import { Pause, Play } from 'lucide-react'

const COLORS = {
  voltage: '#3b82f6',
  current: '#f97316',
  power: '#a855f7',
  soc_ref: '#22c55e',
  soc_ai: '#06b6d4',
  error: '#ef4444',
}

function ChartPanel({
  title, dataKey, data, color, unit, secondKey, secondColor, secondUnit
}: {
  title: string; dataKey: string; data: any[]; color: string; unit: string
  secondKey?: string; secondColor?: string; secondUnit?: string
}) {
  return (
    <div className="chart-container">
      <div className="chart-title">{title}</div>
      <ResponsiveContainer width="100%" height={200}>
        <LineChart data={data} margin={{ top: 4, right: 16, left: 0, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis
            dataKey="elapsed_s"
            tick={{ fontSize: 11, fill: 'var(--text-muted)' }}
            tickFormatter={(v) => `${Math.floor(v / 60)}m`}
            label={{ value: 'Time', position: 'insideBottomRight', offset: -4, fill: 'var(--text-muted)', fontSize: 11 }}
          />
          <YAxis
            tick={{ fontSize: 11, fill: 'var(--text-muted)' }}
            unit={unit}
            width={52}
          />
          <Tooltip
            contentStyle={{
              background: 'var(--bg-card)',
              border: '1px solid var(--bg-border)',
              borderRadius: '6px',
              fontSize: '0.8125rem',
            }}
            labelFormatter={(v) => `${v}s elapsed`}
          />
          {secondKey && <Legend wrapperStyle={{ fontSize: '0.75rem' }} />}
          <Line
            type="monotone"
            dataKey={dataKey}
            stroke={color}
            dot={false}
            strokeWidth={1.5}
            isAnimationActive={false}
            name={title.split(' ')[0]}
          />
          {secondKey && (
            <Line
              type="monotone"
              dataKey={secondKey}
              stroke={secondColor}
              dot={false}
              strokeWidth={1.5}
              strokeDasharray="4 2"
              isAnimationActive={false}
              name="AI SOC"
            />
          )}
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

export function LiveCharts() {
  const [paused, setPaused] = useState(false)
  const { points } = useMeasurements(1000, !paused)
  const { status } = useSimulationStatus(2000)

  const data = points.map(p => ({
    elapsed_s: p.elapsed_s,
    pack_voltage_V: p.pack_voltage_V,
    current_A: p.current_A,
    power_W: p.power_W,
    reference_soc_percent: p.reference_soc_percent,
    ai_soc_percent: p.ai_soc_percent,
    soc_error_percent: p.soc_error_percent,
  }))

  return (
    <div className="page-content">
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">Live Charts</h1>
          <p className="page-subtitle">
            Simulation data — {data.length} samples · Source: Python ECM Model
          </p>
        </div>
        <div className="flex gap-sm items-center">
          <span className={`status-badge ${status?.status ?? 'idle'}`}>
            <span className={`status-dot ${status?.status === 'running' ? 'pulse' : ''}`} />
            {status?.status ?? 'idle'}
          </span>
          <button
            className={`btn ${paused ? 'btn-success' : 'btn-ghost'}`}
            onClick={() => setPaused(p => !p)}
          >
            {paused ? <Play size={14} /> : <Pause size={14} />}
            {paused ? 'Resume Updates' : 'Pause Updates'}
          </button>
        </div>
      </div>

      {data.length === 0 && (
        <div className="alert alert-info mt-md">
          No data yet. Start a simulation from the Dashboard or Configuration page.
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px', marginTop: '16px' }}>
        <ChartPanel
          title="Pack Voltage vs Time"
          dataKey="pack_voltage_V"
          data={data}
          color={COLORS.voltage}
          unit="V"
        />
        <ChartPanel
          title="Current vs Time"
          dataKey="current_A"
          data={data}
          color={COLORS.current}
          unit="A"
        />
        <ChartPanel
          title="Power vs Time"
          dataKey="power_W"
          data={data}
          color={COLORS.power}
          unit="W"
        />
        <ChartPanel
          title="SOC vs Time (Reference & AI)"
          dataKey="reference_soc_percent"
          data={data}
          color={COLORS.soc_ref}
          unit="%"
          secondKey="ai_soc_percent"
          secondColor={COLORS.soc_ai}
        />
        <ChartPanel
          title="SOC Error vs Time (AI − Reference)"
          dataKey="soc_error_percent"
          data={data.filter(d => d.soc_error_percent != null)}
          color={COLORS.error}
          unit="%"
        />
      </div>

      <div className="alert alert-warning mt-lg">
        All data shown is synthetic simulation output. Not physical battery measurements.
      </div>
    </div>
  )
}
