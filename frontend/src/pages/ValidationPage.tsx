/**
 * Validation & Analysis Page
 */

import { useState, useEffect } from 'react'
import { analyzeExperiment, getExperiments, type ExperimentRecord } from '../api/client'
import { BarChart3 } from 'lucide-react'

function MetricRow({ label, value, unit }: { label: string; value: any; unit?: string }) {
  return (
    <div style={{
      display: 'flex', justifyContent: 'space-between', padding: '8px 0',
      borderBottom: '1px solid var(--bg-border)', fontSize: '0.875rem'
    }}>
      <span style={{ color: 'var(--text-secondary)' }}>{label}</span>
      <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--text-primary)' }}>
        {value !== undefined && value !== null ? `${value}${unit ? ' ' + unit : ''}` : '—'}
      </span>
    </div>
  )
}

export function ValidationPage() {
  const [experiments, setExperiments] = useState<ExperimentRecord[]>([])
  const [selected, setSelected] = useState('')
  const [result, setResult] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getExperiments().then(r => setExperiments(r.data)).catch(() => {})
  }, [])

  const analyze = async () => {
    if (!selected) return
    setLoading(true)
    setError(null)
    try {
      const r = await analyzeExperiment(selected)
      setResult(r.data)
    } catch (e: any) {
      setError(e?.response?.data?.detail ?? e.message)
    } finally { setLoading(false) }
  }

  return (
    <div className="page-content">
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">Validation & Analysis</h1>
          <p className="page-subtitle">Compute metrics from saved experiment data</p>
        </div>
      </div>

      <div className="alert alert-warning mt-md">
        <strong>Validation scope:</strong> Metrics compare the AI SOC estimate to the simulated reference SOC
        (Coulomb-counting ground truth within the model). They measure internal model consistency,
        not accuracy against physical battery data. Independent hardware validation requires a calibrated
        BMS or reference instrument.
      </div>

      <div className="card mt-lg">
        <div className="card-header"><span className="card-title">Select Experiment</span></div>
        <div style={{ display: 'flex', gap: '12px', alignItems: 'center', flexWrap: 'wrap' }}>
          <select
            className="form-select"
            style={{ flex: 1, maxWidth: 400 }}
            value={selected}
            onChange={e => setSelected(e.target.value)}
            id="sel-experiment"
          >
            <option value="">— Select experiment —</option>
            {experiments.map(e => (
              <option key={e.id} value={e.id}>{e.name} ({e.id})</option>
            ))}
          </select>
          <button className="btn btn-primary" onClick={analyze} disabled={!selected || loading} id="btn-analyze">
            <BarChart3 size={14} />
            {loading ? 'Analysing…' : 'Analyse'}
          </button>
        </div>
      </div>

      {error && <div className="alert alert-error mt-md">{error}</div>}

      {result && (
        <div className="grid-2 mt-lg">
          <div className="card">
            <div className="card-header"><span className="card-title">Summary</span></div>
            <MetricRow label="Samples" value={result.n_samples} />
          </div>

          {result.ai_vs_reference && !result.ai_vs_reference.error && !result.ai_vs_reference.note && (
            <div className="card">
              <div className="card-header"><span className="card-title">AI vs Reference SOC</span></div>
              <MetricRow label="MAE" value={result.ai_vs_reference.mae} unit="%" />
              <MetricRow label="RMSE" value={result.ai_vs_reference.rmse} unit="%" />
              <MetricRow label="R²" value={result.ai_vs_reference.r2} />
              <MetricRow label="Max |Error|" value={result.ai_vs_reference.max_abs_error} unit="%" />
              <MetricRow label="Mean Error (bias)" value={result.ai_vs_reference.mean_error} unit="%" />
              <MetricRow label="N (AI samples)" value={result.ai_vs_reference.n_samples} />
              {result.ai_note && (
                <div className="alert alert-info" style={{ marginTop: '12px', fontSize: '0.75rem' }}>
                  {result.ai_note}
                </div>
              )}
            </div>
          )}

          {result.ai_vs_reference?.note && (
            <div className="card">
              <div className="card-header"><span className="card-title">AI vs Reference SOC</span></div>
              <div className="alert alert-info">{result.ai_vs_reference.note}</div>
            </div>
          )}

          {result.reference_soc_percent_stats && (
            <div className="card">
              <div className="card-header"><span className="card-title">Reference SOC Statistics</span></div>
              <MetricRow label="Min" value={result.reference_soc_percent_stats.min} unit="%" />
              <MetricRow label="Max" value={result.reference_soc_percent_stats.max} unit="%" />
              <MetricRow label="Mean" value={result.reference_soc_percent_stats.mean} unit="%" />
              <MetricRow label="Std Dev" value={result.reference_soc_percent_stats.std} unit="%" />
            </div>
          )}

          {result.pack_voltage_V_stats && (
            <div className="card">
              <div className="card-header"><span className="card-title">Pack Voltage Statistics</span></div>
              <MetricRow label="Min" value={result.pack_voltage_V_stats.min} unit="V" />
              <MetricRow label="Max" value={result.pack_voltage_V_stats.max} unit="V" />
              <MetricRow label="Mean" value={result.pack_voltage_V_stats.mean} unit="V" />
              <MetricRow label="Std Dev" value={result.pack_voltage_V_stats.std} unit="V" />
            </div>
          )}
        </div>
      )}
    </div>
  )
}
