import { useState, useEffect } from 'react'
import api from '../hooks/useApi'
import type { User } from '../types'

export default function Users() {
  const [users, setUsers] = useState<User[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedUser, setSelectedUser] = useState<number | null>(null)

  useEffect(() => {
    api.get('/users')
      .then(r => setUsers(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="loading">Loading...</div>

  return (
    <div className="page">
      <h1>Users</h1>
      <div className="cards-grid">
        {users.length === 0 ? (
          <div className="card">
            <p className="text-muted">No users loaded yet. Sync watch history from Plex to populate users.</p>
          </div>
        ) : (
          users.map(user => (
            <div key={user.id} className="card user-card">
              {user.avatar_url && <img src={user.avatar_url} alt={user.plex_username} className="avatar" />}
              <h3>{user.display_name || user.plex_username}</h3>
              <span className={`badge ${user.is_admin ? 'badge-info' : ''}`}>
                {user.is_admin ? 'Admin' : 'User'}
              </span>
              <p className="text-muted">
                Taste Profile: {user.has_taste_profile ? '✅ Built' : '❌ Not built'}
              </p>
              <button className="btn-secondary" onClick={() => setSelectedUser(user.id)}>
                View Profile
              </button>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
