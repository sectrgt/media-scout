import { useState, useEffect } from 'react'
import api from '../hooks/useApi'
import type { SystemHealth } from '../types'

export default function Dashboard() {
  const [health, setHealth] = useState<SystemHealth | null>(null)
  const [stats, setStats] = useState({ total_watches: 0, recent_7d: 0, per_user: [] })
  const [recCount, setRecCount] = useState(0)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([
      api.get('/health').then(r => setHealth(r.data)).catch(() => {}),
      api.get('/history/stats').then(r => setStats(r.data)).catch(() => {}),
      api.get('/recommendations?limit=1').then(r => setRecCount(r.data.items?.length || 0)).catch(() => {}),
    ]).finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="loading">Loading...</div>

  return (
    <div className="page">
      <div className="page-header">
        <h1>Dashboard</h1>
        <button className="btn-primary" onClick={() => api.post('/history/sync').then(() => window.location.reload())}>
          🔄 Sync Now
        </button>
      </div>
      <div className="cards-grid">
        <div className="card">
          <h3>System Status</h3>
          <p>Status: <span className={`badge ${health?.setup_complete ? 'badge-success' : 'badge-warning'}`}>
            {health?.status || 'Unknown'}
          </span></p>
          <p className="text-muted">Version: {health?.version}</p>
        </div>
        <div className="card">
          <h3>Services</h3>
          {health?.services && Object.entries(health.services).map(([name, info]) => (
            <div key={name} className="service-row">
              <span style={{ textTransform: 'capitalize' }}>{name}</span>
              <span className={`badge ${info.configured ? 'badge-success' : 'badge-error'}`}>
                {info.configured ? '✓' : '✗'}
              </span>
            </div>
          ))}
        </div>
        <div className="card">
          <h3>Watch Activity</h3>
          <div className="stat-row"><span>Total Watches</span><strong>{stats.total_watches}</strong></div>
          <div className="stat-row"><span>Recent (7d)</span><strong>{stats.recent_7d}</strong></div>
        </div>
        <div className="card">
          <h3>Recommendations</h3>
          <div className="stat-value">{recCount}</div>
          <p className="text-muted">Total generated</p>
        </div>
        {stats.per_user?.length > 0 && (
          <div className="card">
            <h3>Per User</h3>
            {stats.per_user.map((user: any) => (
              <div key={user.plex_username} className="stat-row">
                <span>{user.plex_username}</span><strong>{user.count}</strong>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
