import { useState, useEffect } from 'react'
import api from '../hooks/useApi'

export default function Settings() {
  const [scoring, setScoring] = useState({ genre_weight: 0.3, cast_weight: 0.15, director_weight: 0.1, rating_weight: 0.1, recency_weight: 0.1, diversity_weight: 0.15, llm_weight: 0.1 })
  const [diversity, setDiversity] = useState({ max_same_genre: 3, max_same_director: 2, max_same_cast: 2 })
  const [scheduler, setScheduler] = useState({ enabled: true, sync_interval_hours: 6, recommend_interval_hours: 12 })

  useEffect(() => {
    api.get('/config/scoring').then(r => setScoring(r.data)).catch(() => {})
    api.get('/config/diversity').then(r => setDiversity(r.data)).catch(() => {})
    api.get('/config/scheduler').then(r => setScheduler(r.data)).catch(() => {})
  }, [])

  const handleSave = async (type: string, data: Record<string, unknown>) => {
    await api.post(`/config/${type}`, data)
  }

  return (
    <div className="page">
      <h1>Settings</h1>
      <div className="settings-sections">
        <div className="card">
          <h3>Scoring Weights</h3>
          {Object.entries(scoring).map(([key, val]) => (
            <div key={key} className="setting-row">
              <label>{key.replace(/_/g, ' ')}</label>
              <input type="number" step="0.05" min="0" max="1" value={val}
                onChange={e => setScoring({...scoring, [key]: parseFloat(e.target.value)})} />
            </div>
          ))}
          <button className="btn-primary" onClick={() => handleSave('scoring', scoring)}>Save</button>
        </div>
        <div className="card">
          <h3>Diversity</h3>
          {Object.entries(diversity).map(([key, val]) => (
            <div key={key} className="setting-row">
              <label>{key.replace(/_/g, ' ')}</label>
              <input type="number" value={val}
                onChange={e => setDiversity({...diversity, [key]: parseInt(e.target.value)})} />
            </div>
          ))}
          <button className="btn-primary" onClick={() => handleSave('diversity', diversity)}>Save</button>
        </div>
        <div className="card">
          <h3>Scheduler</h3>
          <label>
            <input type="checkbox" checked={scheduler.enabled}
              onChange={e => setScheduler({...scheduler, enabled: e.target.checked})} />
            Enabled
          </label>
          <div className="setting-row">
            <label>Sync Interval (hours)</label>
            <input type="number" value={scheduler.sync_interval_hours}
              onChange={e => setScheduler({...scheduler, sync_interval_hours: parseInt(e.target.value)})} />
          </div>
          <div className="setting-row">
            <label>Recommend Interval (hours)</label>
            <input type="number" value={scheduler.recommend_interval_hours}
              onChange={e => setScheduler({...scheduler, recommend_interval_hours: parseInt(e.target.value)})} />
          </div>
          <button className="btn-primary" onClick={() => handleSave('scheduler', scheduler)}>Save</button>
        </div>
      </div>
    </div>
  )
}
