import { useState, useEffect } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import api from '../hooks/useApi'
import type { SystemHealth, Notification } from '../types'

export default function Layout({ children }: { children: React.ReactNode }) {
  const location = useLocation()
  const navigate = useNavigate()
  const [health, setHealth] = useState<SystemHealth | null>(null)
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [notifications, setNotifications] = useState<Notification[]>([])
  const [showNotifications, setShowNotifications] = useState(false)
  const [setupNeeded, setSetupNeeded] = useState(false)

  useEffect(() => {
    api.get('/health').then(r => {
      setHealth(r.data)
      if (!r.data.setup_complete) {
        setSetupNeeded(true)
      }
    }).catch(() => {})

    api.get('/notifications?unread_only=true&limit=5').then(r => {
      setNotifications(r.data || [])
    }).catch(() => {})
  }, [location])

  const navItems = [
    { path: '/', label: 'Dashboard', icon: '📊' },
    { path: '/recommendations', label: 'Recommendations', icon: '🎬' },
    { path: '/users', label: 'Users', icon: '👥' },
    { path: '/statistics', label: 'Statistics', icon: '📈' },
    { path: '/decision-log', label: 'Decision Log', icon: '📋' },
    { path: '/settings', label: 'Settings', icon: '⚙️' },
  ]

  const markAllRead = async () => {
    await api.post('/notifications/read-all').catch(() => {})
    setNotifications([])
    setShowNotifications(false)
  }

  if (setupNeeded && location.pathname !== '/setup') {
    navigate('/setup')
  }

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
          <button className="btn-secondary btn-sm" onClick={() => setSidebarOpen(!sidebarOpen)}>☰</button>
          <div style={{ flex: 1 }} />
          <button className="btn-secondary btn-sm" onClick={() => setShowNotifications(!showNotifications)}>
            🔔 {notifications.length > 0 && `(${notifications.length})`}
          </button>
        </header>
        {showNotifications && (
          <div className="card" style={{ position: 'absolute', right: 24, top: 60, zIndex: 200, maxWidth: 360 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
              <strong>Notifications</strong>
              <button className="btn-sm btn-secondary" onClick={markAllRead}>Mark all read</button>
            </div>
            {notifications.length === 0 ? (
              <p className="text-muted">No unread notifications.</p>
            ) : (
              notifications.map(n => (
                <div key={n.id} className="notification-item unread">
                  <div className="notification-content">
                    <div className="notification-title">{n.title}</div>
                    {n.body && <div className="notification-body">{n.body}</div>}
                  </div>
                </div>
              ))
            )}
          </div>
        )}
        <div className="content">
          {children}
        </div>
      </main>
    </div>
  )
}
