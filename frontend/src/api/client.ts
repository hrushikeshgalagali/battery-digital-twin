/**
 * API client for Battery Digital Twin backend.
 * All requests go to /api/* (proxied to localhost:8000 by Vite).
 */

import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

// ── Types ──────────────────────────────────────────────────────────────────

export interface SimulationConfig {
  experiment_name?: string
  series?: number
  parallel?: number
  capacity_Ah?: number
  initial_soc_percent?: number
  duration_s?: number
  dt_s?: number
  load_profile?: string
  custom_breakpoints?: number[][]
  noise_std_v?: number
  noise_std_i?: number
  rng_seed?: number | null
  R0_ohm?: number
  R1_ohm?: number
  C1_F?: number
}

export interface MeasurementPoint {
  timestamp_utc: string
  elapsed_s: number
  pack_voltage_V: number
  current_A: number
  power_W: number
  reference_soc_percent: number
  ai_soc_percent: number | null
  soc_error_percent: number | null
  step_index: number
}

export interface SimulationStatus {
  status: 'idle' | 'running' | 'paused' | 'completed' | 'error'
  experiment_id: string
  experiment_name: string
  progress_percent: number
  completed_steps: number
  total_steps: number
  start_time_utc: string | null
  end_time_utc: string | null
  error_message: string | null
  csv_path: string | null
  current: MeasurementPoint | null
  config?: SimulationConfig | null
}

export interface ModelStatus {
  tf_available: boolean
  joblib_available: boolean
  model_path: string
  scaler_path: string
  model_file_exists: boolean
  scaler_file_exists: boolean
  is_ready: boolean
  n_features: number | null
  window_length: number | null
  output_scale: string
  error_message: string | null
  inference_enabled: boolean
}

export interface ExperimentRecord {
  id: string
  name: string
  status: string
  start_time_utc: string | null
  end_time_utc: string | null
  csv_path: string | null
  notes: string
}

export interface DiagnosticsHealth {
  backend: string
  timestamp_utc: string
  python_version: string
  platform: string
  simulation_engine: { status: string; experiment_id: string | null }
  ai_engine: { ready: boolean; tf_available: boolean; error: string | null }
  directories: Record<string, boolean>
  data_source: string
  hardware_mode: string
}

export interface MatlabStatus {
  matlab_available: boolean
  matlab_version: string | null
  matlab_executable: string | null
  error: string | null
  matlab_scripts_dir: string
  expected_csv_schema: string[]
  integration_mode: string
  instructions: string
}

// ── Simulation endpoints ─────────────────────────────────────────────────────

export const startSimulation = (config: SimulationConfig) =>
  api.post<{ experiment_id: string; status: string }>('/simulation/start', config)

export const pauseSimulation = () =>
  api.post<{ status: string }>('/simulation/pause')

export const resumeSimulation = () =>
  api.post<{ status: string }>('/simulation/resume')

export const stopSimulation = () =>
  api.post<{ status: string }>('/simulation/stop')

export const getSimulationStatus = () =>
  api.get<SimulationStatus>('/simulation/status')

export const getMeasurements = (n = 300) =>
  api.get<MeasurementPoint[]>(`/simulation/measurements?n=${n}`)

export const getProfiles = () =>
  api.get<{ profiles: string[] }>('/simulation/profiles')

export const previewProfile = (name: string, duration_s = 3600, dt_s = 10, capacity_Ah = 2) =>
  api.get<{ profile_name: string; data: { time_s: number; current_A: number }[] }>(
    `/simulation/profile/${name}?duration_s=${duration_s}&dt_s=${dt_s}&capacity_Ah=${capacity_Ah}`
  )

// ── Experiments ───────────────────────────────────────────────────────────────

export const getExperiments = () =>
  api.get<ExperimentRecord[]>('/experiments/')

export const getExperiment = (id: string) =>
  api.get(`/experiments/${id}`)

export const deleteExperiment = (id: string) =>
  api.delete(`/experiments/${id}`)

export const downloadCsv = (id: string) =>
  `/api/experiments/${id}/download`

export const updateNotes = (id: string, notes: string) =>
  api.post(`/experiments/${id}/notes`, { notes })

// ── AI Model ──────────────────────────────────────────────────────────────────

export const getModelStatus = () =>
  api.get<ModelStatus>('/model/status')

export const reloadModel = () =>
  api.post<ModelStatus>('/model/reload')

// ── Validation ────────────────────────────────────────────────────────────────

export const analyzeExperiment = (experiment_id: string) =>
  api.post('/validation/analyze', { experiment_id })

export const compareExperiments = (a: string, b: string) =>
  api.post('/validation/compare', { experiment_id_a: a, experiment_id_b: b })

// ── MATLAB ────────────────────────────────────────────────────────────────────

export const getMatlabStatus = () =>
  api.get<MatlabStatus>('/matlab/status')

// ── Diagnostics ───────────────────────────────────────────────────────────────

export const getHealth = () =>
  api.get<DiagnosticsHealth>('/diagnostics/health')

export const getLog = () =>
  api.get<{ events: { time: string; level: string; message: string }[] }>('/diagnostics/log')

// ── Health check ──────────────────────────────────────────────────────────────

export const healthCheck = () =>
  api.get<{ status: string; version: string }>('/health')

export default api
