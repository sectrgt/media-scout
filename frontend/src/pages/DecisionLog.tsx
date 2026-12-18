import { useState, useEffect } from 'react'
import api from '../hooks/useApi'
import type { DecisionLogEntry } from '../types'

export default function DecisionLog() {
  const [entries, setEntries] = useState<DecisionLogEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('')

  useEffect(() => {
    api.get('/recommendations/decision-log', { params: filter ? { event_type: filter } : {} })
      .then(r => setEntries(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [filter])

  const eventColors: Record<string, string> = {
    sync: 'badge-info',
    recommend: 'badge-success',
    request: 'badge-warning',
    skip: 'badge-error',
    outcome: 'badge-info',
    rebuild: 'badge-warning',
    profile_update: 'badge-success',
  }

  return (
    <div className="page">
      <h1>Decision Log (War Room)</h1>
      <div className="filters">
        <select value={filter} onChange={e => setFilter(e.target.value)}>
          <option value="">All Events</option>
          <option value="sync">Sync</option>
          <option value="recommend">Recommend</option>
          <option value="request">Request</option>
          <option value="skip">Skip</option>
          <option value="outcome">Outcome</option>
          <option value="rebuild">Rebuild</option>
          <option value="profile_update">Profile Update</option>
        </select>
      </div>
      {loading ? (
        <div className="loading">Loading...</div>
      ) : entries.length === 0 ? (
        <div className="card"><p className="text-muted">No log entries yet.</p></div>
      ) : (
        <div className="log-entries">
          {entries.map(entry => (
            <div key={entry.id} className="card log-entry">
              <span className={`badge ${eventColors[entry.event_type] || 'badge-info'}`}>
                {entry.event_type}
              </span>
              <span className="log-title">{entry.title || '—'}</span>
              <span className="text-muted">{new Date(entry.created_at).toLocaleString()}</span>
              {entry.details && (
                <pre className="log-details">{JSON.stringify(entry.details, null, 2)}</pre>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
