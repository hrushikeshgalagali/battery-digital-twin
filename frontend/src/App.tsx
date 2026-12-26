import { Routes, Route, NavLink, useLocation } from 'react-router-dom'
import {
  LayoutDashboard, LineChart, Settings2, Zap, Brain, FlaskConical,
  BarChart3, Code2, Activity, Battery
} from 'lucide-react'
import { Dashboard } from './pages/Dashboard'
import { LiveCharts } from './pages/LiveCharts'
import { SimConfig } from './pages/SimConfig'
import { LoadProfileEditor } from './pages/LoadProfileEditor'
import { AIModelPage } from './pages/AIModelPage'
import { ExperimentsPage } from './pages/ExperimentsPage'
import { ValidationPage } from './pages/ValidationPage'
import { MatlabPage } from './pages/MatlabPage'
import { DiagnosticsPage } from './pages/DiagnosticsPage'
import { useSimulationStatus } from './hooks/useSimulationStatus'

const NAV_ITEMS = [
  { label: 'Dashboard',       path: '/',            icon: LayoutDashboard },
  { label: 'Live Charts',     path: '/charts',      icon: LineChart },
  { label: 'Configuration',   path: '/config',      icon: Settings2 },
  { label: 'Load Profiles',   path: '/load',        icon: Zap },
  { label: 'AI Model',        path: '/ai',          icon: Brain },
  { label: 'Experiments',     path: '/experiments', icon: FlaskConical },
  { label: 'Validation',      path: '/validation',  icon: BarChart3 },
  { label: 'MATLAB',          path: '/matlab',      icon: Code2 },
  { label: 'Diagnostics',     path: '/diagnostics', icon: Activity },
]

export default function App() {
  const { status } = useSimulationStatus(2000)

  const statusClass = status?.status ?? 'idle'

  return (
    <div className="app-layout">
      {/* Sidebar */}
      <aside className="sidebar">
        <div className="sidebar-logo">
          <div className="sidebar-logo-icon">
            <Battery size={18} color="#fff" />
          </div>
          <div>
            <div className="sidebar-logo-text">Battery Twin</div>
            <div className="sidebar-logo-sub">ICR18650 · 3S1P</div>
          </div>
        </div>

        <nav className="sidebar-nav">
          <div className="nav-section-label">Navigation</div>
          {NAV_ITEMS.map(({ label, path, icon: Icon }) => (
            <NavLink
              key={path}
              to={path}
              end={path === '/'}
              className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
            >
              <Icon size={16} className="nav-icon" />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div>Simulation: <span className={`status-badge ${statusClass}`}>{statusClass}</span></div>
          <div style={{ marginTop: '8px', fontSize: '0.6875rem', color: 'var(--text-muted)' }}>
            Final Year Project · EEE
          </div>
        </div>
      </aside>

      {/* Main */}
      <div className="main-content">
        <Routes>
          <Route path="/"            element={<Dashboard />} />
          <Route path="/charts"      element={<LiveCharts />} />
          <Route path="/config"      element={<SimConfig />} />
          <Route path="/load"        element={<LoadProfileEditor />} />
          <Route path="/ai"          element={<AIModelPage />} />
          <Route path="/experiments" element={<ExperimentsPage />} />
          <Route path="/validation"  element={<ValidationPage />} />
          <Route path="/matlab"      element={<MatlabPage />} />
          <Route path="/diagnostics" element={<DiagnosticsPage />} />
        </Routes>
      </div>
    </div>
  )
}
