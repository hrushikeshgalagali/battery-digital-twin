/**
 * MATLAB Integration Page
 */

import { useState, useEffect } from 'react'
import { getMatlabStatus, type MatlabStatus } from '../api/client'
import { RefreshCw, CheckCircle, XCircle } from 'lucide-react'

export function MatlabPage() {
  const [status, setStatus] = useState<MatlabStatus | null>(null)
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const r = await getMatlabStatus()
      setStatus(r.data)
    } catch { }
    finally { setLoading(false) }
  }

  useEffect(() => { load() }, [])

  return (
    <div className="page-content">
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">MATLAB / Simulink Integration</h1>
          <p className="page-subtitle">Status and data exchange instructions</p>
        </div>
        <button className="btn btn-ghost" onClick={load} disabled={loading} id="btn-check-matlab">
          <RefreshCw size={14} />
          Check Status
        </button>
      </div>

      <div className="grid-2 mt-lg">
        <div className="card">
          <div className="card-header"><span className="card-title">MATLAB Status</span></div>
          {status ? (
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px' }}>
                {status.matlab_available
                  ? <CheckCircle size={20} color="var(--accent-green)" />
                  : <XCircle size={20} color="var(--accent-red)" />
                }
                <span style={{ fontWeight: 600, fontSize: '1rem' }}>
                  {status.matlab_available ? 'MATLAB Detected' : 'MATLAB Not Found'}
                </span>
              </div>
              {status.matlab_version && (
                <div style={{ marginBottom: '8px', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                  Version: {status.matlab_version}
                </div>
              )}
              {status.matlab_executable && (
                <div style={{ marginBottom: '8px', fontSize: '0.8125rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                  {status.matlab_executable}
                </div>
              )}
              {status.error && (
                <div className="alert alert-warning mt-md">{status.error}</div>
              )}
              <div style={{ marginTop: '16px' }}>
                <div className="form-label">Integration Mode</div>
                <div style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', marginTop: '4px' }}>
                  {status.integration_mode}
                </div>
              </div>
              <div style={{ marginTop: '12px' }}>
                <div className="form-label">Scripts Directory</div>
                <code style={{ fontSize: '0.875rem' }}>{status.matlab_scripts_dir}</code>
              </div>
            </div>
          ) : (
            <div style={{ color: 'var(--text-muted)', fontSize: '0.875rem' }}>Checking…</div>
          )}
        </div>

        <div className="card">
          <div className="card-header"><span className="card-title">Running the MATLAB Simulation</span></div>
          <ol style={{ marginLeft: '16px', lineHeight: 1.8, fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
            <li>Open MATLAB R2024b</li>
            <li>Navigate to <code>matlab/</code> directory in this project</li>
            <li>Run <code>run_battery_simulation.m</code></li>
            <li>The script saves a CSV to <code>data/experiments/</code></li>
            <li>Return here and use the Import button to load the CSV</li>
            <li>Analyse with the Validation page</li>
          </ol>

          <div style={{ marginTop: '16px' }}>
            <div className="form-label" style={{ marginBottom: '8px' }}>Expected CSV Schema</div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
              {(status?.expected_csv_schema ?? []).map(col => (
                <code key={col} style={{ background: 'var(--bg-surface)', padding: '2px 8px',
                  borderRadius: '4px', fontSize: '0.75rem' }}>{col}</code>
              ))}
            </div>
          </div>

          <div className="alert alert-info mt-lg">
            The Python simulation runs independently of MATLAB. The rest of the application
            continues working even if MATLAB is not installed.
          </div>
        </div>
      </div>

      <div className="card mt-lg">
        <div className="card-header"><span className="card-title">Import MATLAB CSV</span></div>
        <p style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', marginBottom: '12px' }}>
          Upload a CSV exported from the MATLAB simulation for analysis.
          The file must contain at minimum: <code>elapsed_s</code>, <code>pack_voltage_V</code>, <code>current_A</code>.
        </p>
        <form
          id="form-matlab-upload"
          onSubmit={async (e) => {
            e.preventDefault()
            const fd = new FormData(e.currentTarget as HTMLFormElement)
            try {
              const r = await fetch('/api/matlab/import', { method: 'POST', body: fd })
              const d = await r.json()
              alert(d.note ?? 'Imported!')
            } catch { alert('Upload failed') }
          }}
        >
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            <input type="file" name="file" accept=".csv" className="form-input" style={{ flex: 1 }} />
            <button type="submit" className="btn btn-primary" id="btn-matlab-import">Import CSV</button>
          </div>
        </form>
      </div>
    </div>
  )
}
