import { useState, useEffect } from 'react'
import api from '../hooks/useApi'

export default function Settings() {
  const [scoring, setScoring] = useState({ genre_weight: 0.3, cast_weight: 0.15, director_weight: 0.1, rating_weight: 0.1, recency_weight: 0.1, diversity_weight: 0.15, llm_weight: 0.1 })
  const [diversity, setDiversity] = useState({ max_same_genre: 3, max_same_director: 2, max_same_cast: 2 })
  const [scheduler, setScheduler] = useState({ enabled: true, sync_interval_hours: 6, recommend_interval_hours: 12 })
  const [saveMsg, setSaveMsg] = useState('')

  useEffect(() => {
    api.get('/config/scoring').then(r => setScoring(r.data)).catch(() => {})
    api.get('/config/diversity').then(r => setDiversity(r.data)).catch(() => {})
    api.get('/config/scheduler').then(r => setScheduler(r.data)).catch(() => {})
  }, [])

  const handleSave = async (type: string, data: Record<string, unknown>) => {
    await api.post(`/config/${type}`, data)
    setSaveMsg(`${type.charAt(0).toUpperCase() + type.slice(1)} settings saved`)
    setTimeout(() => setSaveMsg(''), 3000)
  }

  const handleBackup = async () => {
    try {
      const res = await api.get('/health')
      const config = { scoring, diversity, scheduler, version: res.data.version, timestamp: new Date().toISOString() }
      const blob = new Blob([JSON.stringify(config, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `media-scout-backup-${new Date().toISOString().slice(0, 10)}.json`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) { setSaveMsg('Backup failed') }
  }

  return (
    <div className="page">
      <div className="page-header">
        <h1>Settings</h1>
        {saveMsg && <span className="badge badge-success">{saveMsg}</span>}
      </div>
      <div className="settings-sections">
        <div className="card">
          <h3>Scoring Weights</h3>
          {Object.entries(scoring).map(([key, val]) => (
            <div key={key} className="setting-row">
              <label>{key.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())}</label>
              <input type="number" step="0.05" min="0" max="1" value={val} style={{ width: 80 }}
                onChange={e => setScoring({ ...scoring, [key]: parseFloat(e.target.value) })} />
            </div>
          ))}
          <button className="btn-primary btn-sm" style={{ marginTop: 12 }} onClick={() => handleSave('scoring', scoring)}>Save Scoring</button>
        </div>

        <div className="card">
          <h3>Diversity Settings</h3>
          {Object.entries(diversity).map(([key, val]) => (
            <div key={key} className="setting-row">
              <label>{key.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())}</label>
              <input type="number" value={val} style={{ width: 80 }}
                onChange={e => setDiversity({ ...diversity, [key]: parseInt(e.target.value) })} />
            </div>
          ))}
          <button className="btn-primary btn-sm" style={{ marginTop: 12 }} onClick={() => handleSave('diversity', diversity)}>Save Diversity</button>
        </div>

        <div className="card">
          <h3>Scheduler</h3>
          <label className="inline">
            <input type="checkbox" checked={scheduler.enabled}
              onChange={e => setScheduler({ ...scheduler, enabled: e.target.checked })} />
            Enabled
          </label>
          <div className="setting-row">
            <label>Sync Interval (hours)</label>
            <input type="number" value={scheduler.sync_interval_hours} style={{ width: 80 }}
              onChange={e => setScheduler({ ...scheduler, sync_interval_hours: parseInt(e.target.value) })} />
          </div>
          <div className="setting-row">
            <label>Recommend Interval (hours)</label>
            <input type="number" value={scheduler.recommend_interval_hours} style={{ width: 80 }}
              onChange={e => setScheduler({ ...scheduler, recommend_interval_hours: parseInt(e.target.value) })} />
          </div>
          <button className="btn-primary btn-sm" style={{ marginTop: 12 }} onClick={() => handleSave('scheduler', scheduler)}>Save Scheduler</button>
        </div>

        <div className="card">
          <h3>Backup & Restore</h3>
          <p className="text-muted">Export current configuration for backup.</p>
          <div className="backup-section" style={{ marginTop: 12 }}>
            <button className="btn-primary btn-sm" onClick={handleBackup}>📥 Download Backup</button>
          </div>
        </div>
      </div>
    </div>
  )
}
