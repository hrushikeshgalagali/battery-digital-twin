/**
 * Load Profile Editor Page
 */

import { useState } from 'react'
import { previewProfile } from '../api/client'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'
import { Eye } from 'lucide-react'

const PROFILES = [
  { value: 'constant_low', label: 'Constant Low (0.5 C)', desc: 'Steady 0.5 C discharge. Suitable for baseline experiments.' },
  { value: 'constant_moderate', label: 'Constant Moderate (1.0 C)', desc: '1 C discharge. Full capacity in ~1 hour.' },
  { value: 'step_load', label: 'Step Load', desc: '0.5 C for first half, 1.5 C for second half. Tests step response.' },
  { value: 'pulsed_load', label: 'Pulsed Load', desc: 'Alternating 1 C on / 0 A off. Simulates intermittent motor loads.' },
  { value: 'variable_load', label: 'Variable / Sinusoidal', desc: 'Smoothly varying 0.2–1.2 C. Reflects dynamic real-world loads.' },
]

export function LoadProfileEditor() {
  const [selected, setSelected] = useState('constant_low')
  const [preview, setPreview] = useState<{ time_s: number; current_A: number }[] | null>(null)
  const [loading, setLoading] = useState(false)
  const [capacity, setCapacity] = useState(2.0)
  const [duration, setDuration] = useState(3600)

  const profile = PROFILES.find(p => p.value === selected)!

  const loadPreview = async () => {
    setLoading(true)
    try {
      const res = await previewProfile(selected, duration, Math.max(1, duration / 200), capacity)
      setPreview(res.data.data)
    } catch { setPreview(null) }
    finally { setLoading(false) }
  }

  return (
    <div className="page-content">
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">Load Profile Editor</h1>
          <p className="page-subtitle">
            Select and preview simulated load current profiles
          </p>
        </div>
      </div>

      <div className="alert alert-warning mt-md">
        Load profiles are simulated current draws. They do NOT send commands to physical hardware or motors.
      </div>

      <div className="grid-2 mt-lg">
        <div className="card">
          <div className="card-header"><span className="card-title">Select Profile</span></div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {PROFILES.map(p => (
              <div
                key={p.value}
                onClick={() => setSelected(p.value)}
                style={{
                  padding: '12px',
                  borderRadius: '8px',
                  cursor: 'pointer',
                  border: `1px solid ${selected === p.value ? 'var(--accent-blue)' : 'var(--bg-border)'}`,
                  background: selected === p.value ? 'rgba(59,130,246,0.08)' : 'transparent',
                  transition: 'all 0.15s',
                }}
              >
                <div style={{
                  fontWeight: 600, fontSize: '0.875rem',
                  color: selected === p.value ? 'var(--accent-blue)' : 'var(--text-primary)'
                }}>{p.label}</div>
                <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', marginTop: '4px' }}>
                  {p.desc}
                </div>
              </div>
            ))}
          </div>

          <div style={{ marginTop: '16px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
            <div className="form-group">
              <label className="form-label">Capacity (Ah)</label>
              <input className="form-input" type="number" min={0.1} max={50} step={0.1}
                value={capacity} onChange={e => setCapacity(parseFloat(e.target.value))} />
            </div>
            <div className="form-group">
              <label className="form-label">Duration (s)</label>
              <input className="form-input" type="number" min={60} max={86400} step={60}
                value={duration} onChange={e => setDuration(parseInt(e.target.value))} />
            </div>
            <button className="btn btn-primary" onClick={loadPreview} disabled={loading} id="btn-preview-profile">
              <Eye size={14} />
              {loading ? 'Loading…' : 'Preview Profile'}
            </button>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <span className="card-title">{profile.label}</span>
          </div>
          <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', marginBottom: '16px' }}>
            {profile.desc}
          </p>
          {preview ? (
            <ResponsiveContainer width="100%" height={280}>
              <LineChart data={preview} margin={{ top: 4, right: 16, left: 0, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis
                  dataKey="time_s"
                  tick={{ fontSize: 11 }}
                  tickFormatter={v => `${Math.floor(v / 60)}m`}
                />
                <YAxis tick={{ fontSize: 11 }} unit="A" width={46} />
                <Tooltip
                  contentStyle={{ background: 'var(--bg-card)', border: '1px solid var(--bg-border)', borderRadius: '6px' }}
                  formatter={(v: any) => [`${parseFloat(v).toFixed(3)} A`, 'Current']}
                  labelFormatter={v => `${v}s`}
                />
                <Line
                  type="stepAfter"
                  dataKey="current_A"
                  stroke="var(--accent-orange)"
                  dot={false}
                  strokeWidth={2}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div style={{
              height: 280, display: 'flex', alignItems: 'center', justifyContent: 'center',
              color: 'var(--text-muted)', fontSize: '0.875rem'
            }}>
              Click "Preview Profile" to render the load curve
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
