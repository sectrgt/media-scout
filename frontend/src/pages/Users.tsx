import { useState, useEffect } from 'react'
import api from '../hooks/useApi'
import type { User, TasteManifest } from '../types'

export default function Users() {
  const [users, setUsers] = useState<User[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedUserId, setSelectedUserId] = useState<number | null>(null)
  const [manifest, setManifest] = useState<TasteManifest | null>(null)
  const [manifestLoading, setManifestLoading] = useState(false)

  useEffect(() => {
    api.get('/users')
      .then(r => setUsers(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  const viewProfile = async (userId: number) => {
    setSelectedUserId(userId)
    setManifestLoading(true)
    const res = await api.get(`/users/${userId}/profile`)
    setManifest(res.data.taste_manifest)
    setManifestLoading(false)
  }

  if (loading) return <div className="loading">Loading...</div>

  return (
    <div className="page">
      <h1>Users</h1>
      <div className="cards-grid">
        {users.length === 0 ? (
          <div className="card">
            <p className="text-muted">No users loaded yet. Sync watch history from the Dashboard to populate users.</p>
          </div>
        ) : (
          users.map(user => (
            <div key={user.id} className="card user-card">
              {user.avatar_url && <img src={user.avatar_url} alt={user.plex_username} className="avatar" />}
              <h3>{user.display_name || user.plex_username}</h3>
              <span className={`badge ${user.is_admin ? 'badge-info' : 'badge-success'}`}>
                {user.is_admin ? 'Admin' : 'User'}
              </span>
              <p className="text-muted">
                Taste Profile: {user.has_taste_profile ? '✅ Built' : '❌ Not built'}
              </p>
              <button className="btn-secondary btn-sm" onClick={() => viewProfile(user.id)}>View Profile</button>
            </div>
          ))
        )}
      </div>

      {selectedUserId && (
        <div style={{ marginTop: 24 }}>
          <div className="card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3>Taste Profile</h3>
              <button className="btn-secondary btn-sm" onClick={() => setSelectedUserId(null)}>✕ Close</button>
            </div>
            {manifestLoading ? (
              <div className="loading">Loading profile...</div>
            ) : manifest ? (
              <div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
                  <div>
                    <strong>Top Genres</strong>
                    <div className="score-breakdown">
                      {Object.entries(manifest.genres || {}).slice(0, 10).map(([k, v]) => (
                        <div key={k} className="score-item"><span>{k}</span><span>{(v * 100).toFixed(0)}%</span></div>
                      ))}
                    </div>
                  </div>
                  <div>
                    <strong>Top Directors</strong>
                    <div className="score-breakdown">
                      {Object.entries(manifest.directors || {}).slice(0, 10).map(([k, v]) => (
                        <div key={k} className="score-item"><span>{k}</span><span>{(v * 100).toFixed(0)}%</span></div>
                      ))}
                    </div>
                  </div>
                  <div>
                    <strong>Top Actors</strong>
                    <div className="score-breakdown">
                      {Object.entries(manifest.actors || {}).slice(0, 10).map(([k, v]) => (
                        <div key={k} className="score-item"><span>{k}</span><span>{(v * 100).toFixed(0)}%</span></div>
                      ))}
                    </div>
                  </div>
                  <div>
                    <strong>Decades</strong>
                    <div className="score-breakdown">
                      {Object.entries(manifest.decades || {}).map(([k, v]) => (
                        <div key={k} className="score-item"><span>{k}</span><span>{(v * 100).toFixed(0)}%</span></div>
                      ))}
                    </div>
                  </div>
                </div>
                <div style={{ marginTop: 16 }}>
                  <strong>Mood:</strong> <span className="text-muted">{manifest.mood || 'Not detected'}</span>
                  <span style={{ marginLeft: 16 }}><strong>Total Watched:</strong> {manifest.total_watched}</span>
                  <span style={{ marginLeft: 16 }}><strong>Avg Completion:</strong> {manifest.avg_completion_pct}%</span>
                </div>
              </div>
            ) : (
              <p className="text-muted">No taste profile built yet. Generate recommendations to build it.</p>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
