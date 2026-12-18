import { useState, useEffect } from 'react'
import api from '../hooks/useApi'
import type { Recommendation } from '../types'

export default function Recommendations() {
  const [recs, setRecs] = useState<Recommendation[]>([])
  const [loading, setLoading] = useState(true)
  const [dryRun, setDryRun] = useState(true)

  useEffect(() => {
    api.get('/recommendations')
      .then(r => setRecs(r.data.items || []))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  const handleGenerate = async () => {
    await api.post(`/recommendations/generate?dry_run=${dryRun}`)
  }

  return (
    <div className="page">
      <div className="page-header">
        <h1>Recommendations</h1>
        <div className="actions">
          <label>
            <input type="checkbox" checked={dryRun} onChange={e => setDryRun(e.target.checked)} />
            Dry Run (preview only)
          </label>
          <button className="btn-primary" onClick={handleGenerate}>Generate</button>
        </div>
      </div>
      {loading ? (
        <div className="loading">Loading...</div>
      ) : recs.length === 0 ? (
        <div className="card">
          <p className="text-muted">No recommendations yet. Click "Generate" to create recommendations.</p>
        </div>
      ) : (
        <div className="recs-grid">
          {recs.map(rec => (
            <div key={rec.id} className="card rec-card">
              {rec.poster_path && (
                <img src={`https://image.tmdb.org/t/p/w300${rec.poster_path}`} alt={rec.title} />
              )}
              <h3>{rec.title}</h3>
              <div className="score-badge">Score: {(rec.total_score * 100).toFixed(0)}%</div>
              <p className="text-muted">{rec.overview?.slice(0, 200)}...</p>
              {rec.llm_reason && <p className="llm-reason">🤖 {rec.llm_reason}</p>}
              <div className="score-breakdown">
                {Object.entries(rec.score_breakdown || {}).map(([key, val]) => (
                  <div key={key} className="score-item">
                    <span>{key}</span>
                    <span>{(val * 100).toFixed(0)}%</span>
                  </div>
                ))}
              </div>
              <div className="rec-actions">
                <button className="btn-primary" onClick={() => api.post(`/recommendations/${rec.id}/approve`)}>Approve</button>
                <button className="btn-secondary" onClick={() => api.post(`/recommendations/${rec.id}/reject`)}>Reject</button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
