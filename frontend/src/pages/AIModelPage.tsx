/**
 * AI Model Management Page
 */

import { useState, useEffect } from 'react'
import { getModelStatus, reloadModel, type ModelStatus } from '../api/client'
import { RefreshCw, CheckCircle, XCircle, AlertTriangle } from 'lucide-react'

function StatusRow({ label, ok, value }: { label: string; ok: boolean | null; value: string }) {
  const icon = ok === null
    ? <AlertTriangle size={14} color="var(--accent-yellow)" />
    : ok
    ? <CheckCircle size={14} color="var(--accent-green)" />
    : <XCircle size={14} color="var(--accent-red)" />
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '6px 0',
      borderBottom: '1px solid var(--bg-border)', fontSize: '0.875rem' }}>
      {icon}
      <span style={{ flex: 1, color: 'var(--text-secondary)' }}>{label}</span>
      <span style={{ color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', fontSize: '0.8125rem' }}>
        {value}
      </span>
    </div>
  )
}

export function AIModelPage() {
  const [model, setModel] = useState<ModelStatus | null>(null)
  const [loading, setLoading] = useState(false)

  const load = async () => {
    try {
      const r = await getModelStatus()
      setModel(r.data)
    } catch { }
  }

  const reload = async () => {
    setLoading(true)
    try {
      const r = await reloadModel()
      setModel(r.data)
    } catch { }
    finally { setLoading(false) }
  }

  useEffect(() => { load() }, [])

  return (
    <div className="page-content">
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">AI Model Management</h1>
          <p className="page-subtitle">CNN SOC estimation model status and compatibility</p>
        </div>
        <button className="btn btn-ghost" onClick={reload} disabled={loading} id="btn-reload-model">
          <RefreshCw size={14} className={loading ? 'spin' : ''} />
          Reload Model
        </button>
      </div>

      <div className="grid-2 mt-lg">
        <div className="card">
          <div className="card-header"><span className="card-title">Model Status</span></div>
          {model ? (
            <>
              <StatusRow label="TensorFlow available" ok={model.tf_available} value={model.tf_available ? 'Yes' : 'Not installed'} />
              <StatusRow label="joblib available" ok={model.joblib_available} value={model.joblib_available ? 'Yes' : 'Not installed'} />
              <StatusRow label="Model file" ok={model.model_file_exists} value={model.model_file_exists ? 'Found' : 'Missing'} />
              <StatusRow label="Scaler file" ok={model.scaler_file_exists} value={model.scaler_file_exists ? 'Found' : 'Missing'} />
              <StatusRow label="Inference enabled" ok={model.is_ready} value={model.is_ready ? '✓ ENABLED' : '✗ DISABLED'} />
              <StatusRow label="Features (n)" ok={model.n_features != null} value={model.n_features != null ? String(model.n_features) : '—'} />
              <StatusRow label="Window length" ok={model.window_length != null} value={model.window_length != null ? `${model.window_length} steps` : '—'} />
              <StatusRow label="Output scale" ok={null} value={model.output_scale} />
            </>
          ) : <div style={{ color: 'var(--text-muted)', fontSize: '0.875rem' }}>Loading…</div>}
        </div>

        <div className="card">
          <div className="card-header"><span className="card-title">File Paths</span></div>
          {model && (
            <>
              <div style={{ marginBottom: '12px' }}>
                <div className="form-label">Model path</div>
                <code style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
                  {model.model_path}
                </code>
              </div>
              <div>
                <div className="form-label">Scaler path</div>
                <code style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>
                  {model.scaler_path}
                </code>
              </div>
            </>
          )}

          {model?.error_message && (
            <div className="alert alert-error mt-md">
              {model.error_message}
            </div>
          )}

          <div className="alert alert-info mt-lg">
            <div style={{ fontWeight: 600, marginBottom: '4px' }}>Placing model files</div>
            <ol style={{ marginLeft: '16px', fontSize: '0.8125rem', lineHeight: 1.6 }}>
              <li>Copy <code>soc_cnn_model.keras</code> to <code>models/</code></li>
              <li>Copy <code>soc_scaler.pkl</code> to <code>models/</code></li>
              <li>Click "Reload Model"</li>
              <li>The system will check feature/shape compatibility</li>
            </ol>
          </div>
        </div>
      </div>

      <div className="card mt-lg">
        <div className="card-header"><span className="card-title">Feature Compatibility Notes</span></div>
        <div style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', lineHeight: 1.7 }}>
          <p>Your previous model used 3 features: <code>[cell_voltage_V, current_A, temperature_C]</code>.</p>
          <p style={{ marginTop: '8px' }}>Since no temperature sensor is used in this project, the system checks if the loaded model and scaler
          both expect <strong>2 features</strong> (<code>cell_voltage_V, current_A</code>).</p>
          <p style={{ marginTop: '8px' }}>If the scaler or model was trained with 3 features (temperature),
          inference is <strong>disabled automatically</strong> with an explanation.
          A synthetic constant temperature is <strong>never inserted</strong>.</p>
          <p style={{ marginTop: '8px' }}>If inference is disabled, the simulation continues in <strong>reference-SOC-only mode</strong> (Coulomb counting).</p>
        </div>
      </div>
    </div>
  )
}
