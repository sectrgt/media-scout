import { useState, useEffect } from 'react'
import api from '../hooks/useApi'

export default function Statistics() {
  const [stats, setStats] = useState({ total_watches: 0, recent_7d: 0, per_user: [] })

  useEffect(() => {
    api.get('/history/stats').then(r => setStats(r.data)).catch(() => {})
  }, [])

  return (
    <div className="page">
      <h1>Statistics</h1>
      <div className="cards-grid">
        <div className="card">
          <h3>Total Watches</h3>
          <div className="stat-value">{stats.total_watches}</div>
        </div>
        <div className="card">
          <h3>Recent (7 days)</h3>
          <div className="stat-value">{stats.recent_7d}</div>
        </div>
        <div className="card">
          <h3>Per User</h3>
          {stats.per_user.length === 0 ? (
            <p className="text-muted">No data yet.</p>
          ) : (
            stats.per_user.map((user: any) => (
              <div key={user.plex_username} className="stat-row">
                <span>{user.plex_username}</span>
                <span>{user.count}</span>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  )
}
