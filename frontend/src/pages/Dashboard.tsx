import { useState, useEffect } from 'react'
import api from '../hooks/useApi'
import type { SystemHealth } from '../types'

export default function Dashboard() {
  const [health, setHealth] = useState<SystemHealth | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get('/health')
      .then(r => setHealth(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="loading">Loading...</div>

  return (
    <div className="page">
      <h1>Dashboard</h1>
      <div className="cards-grid">
        <div className="card">
          <h3>System Status</h3>
          <p>Status: <span className={`badge ${health?.setup_complete ? 'badge-success' : 'badge-warning'}`}>
            {health?.status || 'Unknown'}
          </span></p>
          <p>Version: {health?.version}</p>
        </div>
        <div className="card">
          <h3>Services</h3>
          {health?.services && Object.entries(health.services).map(([name, info]) => (
            <div key={name} className="service-row">
              <span>{name}</span>
              <span className={`badge ${info.configured ? 'badge-success' : 'badge-error'}`}>
                {info.configured ? 'Configured' : 'Not Set'}
              </span>
            </div>
          ))}
        </div>
        <div className="card">
          <h3>Recent Recommendations</h3>
          <p className="text-muted">No recommendations yet — generate some from the Recommendations page.</p>
        </div>
        <div className="card">
          <h3>Watch Activity</h3>
          <p className="text-muted">Watch history sync will populate this after setup.</p>
        </div>
      </div>
    </div>
  )
}
