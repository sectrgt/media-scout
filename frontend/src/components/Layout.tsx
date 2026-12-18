import { useState, useEffect } from 'react'
import { Link, useLocation } from 'react-router-dom'
import api from '../hooks/useApi'
import type { SystemHealth } from '../types'

export default function Layout({ children }: { children: React.ReactNode }) {
  const location = useLocation()
  const [health, setHealth] = useState<SystemHealth | null>(null)
  const [sidebarOpen, setSidebarOpen] = useState(true)

  useEffect(() => {
    api.get('/health').then(r => setHealth(r.data)).catch(() => {})
  }, [])

  const navItems = [
    { path: '/', label: 'Dashboard', icon: '📊' },
    { path: '/recommendations', label: 'Recommendations', icon: '🎬' },
    { path: '/users', label: 'Users', icon: '👥' },
    { path: '/statistics', label: 'Statistics', icon: '📈' },
    { path: '/decision-log', label: 'Decision Log', icon: '📋' },
    { path: '/settings', label: 'Settings', icon: '⚙️' },
  ]

  return (
    <div className="layout">
      <aside className={`sidebar ${sidebarOpen ? '' : 'collapsed'}`}>
        <div className="sidebar-header">
          <span className="logo">🎬 MediaScout</span>
        </div>
        <nav className="sidebar-nav">
          {navItems.map(item => (
            <Link
              key={item.path}
              to={item.path}
              className={`nav-item ${location.pathname === item.path ? 'active' : ''}`}
            >
              <span className="nav-icon">{item.icon}</span>
              <span className="nav-label">{item.label}</span>
            </Link>
          ))}
        </nav>
        <div className="sidebar-footer">
          {health && (
            <div className="health-status">
              <span className={`badge ${health.setup_complete ? 'badge-success' : 'badge-warning'}`}>
                {health.setup_complete ? 'Online' : 'Setup Needed'}
              </span>
              <span className="version">v{health.version}</span>
            </div>
          )}
        </div>
      </aside>
      <main className="main-content">
        <header className="topbar">
          <button className="btn-secondary" onClick={() => setSidebarOpen(!sidebarOpen)}>
            ☰
          </button>
        </header>
        <div className="content">
          {children}
        </div>
      </main>
    </div>
  )
}
