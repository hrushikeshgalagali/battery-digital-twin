/**
 * Experiments Management Page
 */

import { useState, useEffect } from 'react'
import { getExperiments, deleteExperiment, downloadCsv, updateNotes, type ExperimentRecord } from '../api/client'
import { Trash2, Download, RefreshCw, FileText } from 'lucide-react'

export function ExperimentsPage() {
  const [experiments, setExperiments] = useState<ExperimentRecord[]>([])
  const [loading, setLoading] = useState(false)
  const [notes, setNotes] = useState<Record<string, string>>({})

  const load = async () => {
    setLoading(true)
    try {
      const r = await getExperiments()
      setExperiments(r.data)
    } catch { }
    finally { setLoading(false) }
  }

  useEffect(() => { load() }, [])

  const handleDelete = async (id: string) => {
    if (!confirm('Delete this experiment?')) return
    await deleteExperiment(id)
    load()
  }

  const handleSaveNotes = async (id: string) => {
    await updateNotes(id, notes[id] ?? '')
  }

  const formatTime = (t: string | null) => {
    if (!t) return '—'
    return new Date(t).toLocaleString()
  }

  const statusClass = (s: string) => {
    const map: Record<string, string> = {
      completed: 'completed', running: 'running', error: 'error', idle: 'idle'
    }
    return map[s] ?? 'idle'
  }

  return (
    <div className="page-content">
      <div className="page-header">
        <div className="page-title-group">
          <h1 className="page-title">Experiments</h1>
          <p className="page-subtitle">{experiments.length} saved experiments</p>
        </div>
        <button className="btn btn-ghost" onClick={load} disabled={loading} id="btn-refresh-experiments">
          <RefreshCw size={14} />
          Refresh
        </button>
      </div>

      {experiments.length === 0 ? (
        <div className="card mt-lg">
          <div style={{ textAlign: 'center', padding: '32px', color: 'var(--text-muted)' }}>
            <FileText size={32} style={{ margin: '0 auto 12px', display: 'block', opacity: 0.4 }} />
            No experiments yet. Start a simulation to create one.
          </div>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', marginTop: '16px' }}>
          {experiments.map(exp => (
            <div key={exp.id} className="card">
              <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '16px' }}>
                <div style={{ flex: 1 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                    <span style={{ fontWeight: 600, fontSize: '1rem' }}>{exp.name}</span>
                    <span className={`status-badge ${statusClass(exp.status)}`}>
                      <span className="status-dot" />
                      {exp.status}
                    </span>
                  </div>
                  <div style={{ fontSize: '0.8125rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                    ID: {exp.id}
                  </div>
                  <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', marginTop: '4px' }}>
                    Started: {formatTime(exp.start_time_utc)} ·
                    Ended: {formatTime(exp.end_time_utc)}
                  </div>
                  {exp.csv_path && (
                    <div style={{ fontSize: '0.8125rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                      CSV: {exp.csv_path}
                    </div>
                  )}
                </div>
                <div style={{ display: 'flex', gap: '8px', flexShrink: 0 }}>
                  {exp.csv_path && (
                    <a
                      href={downloadCsv(exp.id)}
                      className="btn btn-ghost btn-sm"
                      download
                    >
                      <Download size={13} /> CSV
                    </a>
                  )}
                  <button
                    className="btn btn-danger btn-sm"
                    onClick={() => handleDelete(exp.id)}
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              </div>

              {/* Notes */}
              <div style={{ marginTop: '12px' }}>
                <label className="form-label">Notes</label>
                <div style={{ display: 'flex', gap: '8px', marginTop: '4px' }}>
                  <input
                    className="form-input"
                    type="text"
                    placeholder="Add experiment notes…"
                    value={notes[exp.id] ?? exp.notes ?? ''}
                    onChange={e => setNotes(n => ({ ...n, [exp.id]: e.target.value }))}
                  />
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={() => handleSaveNotes(exp.id)}
                  >Save</button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
