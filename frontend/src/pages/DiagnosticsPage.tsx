/**
 * System Diagnostics Page
 */

import { useState, useEffect } from 'react'
import { getHealth, getLog } from '../api/client'
import { RefreshCw, CheckCircle, XCircle } from 'lucide-react'

export function DiagnosticsPage() {
  const [health, setHealth] = useState<any>(null)
  const [log, setLog] = useState<any[]>([])
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const [h, l] = await Promise.all([getHealth(), getLog()])
      setHealth(h.data)
      setLog(l.data.events ?? [])
    } catch { }
    finally { setLoading(false) }
  }

  useEffect(() => { load() }, [])

  const StatusIcon = ({ ok }: { ok: boolean }) =>
    ok ? <CheckCircle size={14} color="var(--accent-green)" />
       : <XCircle size={14} color="var(--accent-red)" />

  return (
    <div className="page-content">
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">System Diagnostics</h1>
          <p className="page-subtitle">Backend health, engine status, and event log</p>
        </div>
        <button className="btn btn-ghost" onClick={load} disabled={loading} id="btn-refresh-diagnostics">
          <RefreshCw size={14} />
          Refresh
        </button>
      </div>

      {!health && !loading && (
        <div className="alert alert-error mt-md">
          Cannot reach backend. Ensure the FastAPI server is running on port 8000.
          <br /><code style={{ fontSize: '0.875rem' }}>cd backend && uvicorn app.main:app --reload --port 8000</code>
        </div>
      )}

      {health && (
        <div className="grid-2 mt-lg">
          <div className="card">
            <div className="card-header"><span className="card-title">System</span></div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '0.875rem' }}>
              <Row label="Backend" value={health.backend} ok={health.backend === 'ok'} />
              <Row label="Timestamp (UTC)" value={health.timestamp_utc} />
              <Row label="Python" value={health.python_version?.split(' ')[0]} />
              <Row label="Platform" value={health.platform} />
              <Row label="Data Source" value={health.data_source} />
              <Row label="Hardware Mode" value={health.hardware_mode} />
            </div>
          </div>

          <div className="card">
            <div className="card-header"><span className="card-title">Engines</span></div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '0.875rem' }}>
              <Row
                label="Simulation Engine"
                value={health.simulation_engine?.status ?? '—'}
                ok={health.simulation_engine?.status !== 'error'}
              />
              <Row
                label="AI Engine"
                value={health.ai_engine?.ready ? 'ready' : 'disabled'}
                ok={health.ai_engine?.ready}
              />
              <Row
                label="TensorFlow"
                value={health.ai_engine?.tf_available ? 'available' : 'not installed'}
                ok={health.ai_engine?.tf_available}
              />
              {health.ai_engine?.error && (
                <div className="alert alert-warning" style={{ fontSize: '0.75rem' }}>
                  {health.ai_engine.error}
                </div>
              )}
            </div>
          </div>

          <div className="card">
            <div className="card-header"><span className="card-title">Directories</span></div>
            {health.directories && Object.entries(health.directories).map(([dir, exists]) => (
              <div key={dir} style={{ display: 'flex', alignItems: 'center', gap: '8px',
                padding: '6px 0', borderBottom: '1px solid var(--bg-border)', fontSize: '0.875rem' }}>
                <StatusIcon ok={!!exists} />
                <code style={{ flex: 1 }}>{dir}</code>
                <span style={{ color: exists ? 'var(--accent-green)' : 'var(--accent-red)', fontSize: '0.75rem' }}>
                  {exists ? 'exists' : 'missing'}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="card mt-lg">
        <div className="card-header"><span className="card-title">Event Log</span></div>
        {log.length === 0 ? (
          <div style={{ color: 'var(--text-muted)', fontSize: '0.875rem' }}>No events recorded.</div>
        ) : (
          <div style={{ maxHeight: '300px', overflowY: 'auto' }}>
            {log.map((e, i) => (
              <div key={i} style={{
                display: 'flex', gap: '12px', padding: '5px 0',
                borderBottom: '1px solid var(--bg-border)', fontSize: '0.8125rem'
              }}>
                <span style={{ color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', flexShrink: 0 }}>
                  {e.time?.split('T')[1]?.slice(0, 8)}
                </span>
                <span style={{
                  color: e.level === 'ERROR' ? 'var(--accent-red)' :
                    e.level === 'WARNING' ? 'var(--accent-yellow)' : 'var(--text-muted)',
                  width: 60, flexShrink: 0
                }}>{e.level}</span>
                <span style={{ color: 'var(--text-secondary)' }}>{e.message}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

function Row({ label, value, ok }: { label: string; value: any; ok?: boolean }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '8px',
      padding: '6px 0', borderBottom: '1px solid var(--bg-border)' }}>
      {ok !== undefined && (
        ok ? <CheckCircle size={13} color="var(--accent-green)" />
           : <XCircle size={13} color="var(--accent-red)" />
      )}
      <span style={{ flex: 1, color: 'var(--text-secondary)' }}>{label}</span>
      <span style={{ color: 'var(--text-primary)', fontSize: '0.8125rem' }}>{String(value ?? '—')}</span>
    </div>
  )
}
