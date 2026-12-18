import { useState, useEffect } from 'react'
import api from '../hooks/useApi'
import type { Recommendation } from '../types'

export default function Recommendations() {
  const [recs, setRecs] = useState<Recommendation[]>([])
  const [loading, setLoading] = useState(true)
  const [dryRun, setDryRun] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [genResult, setGenResult] = useState<any>(null)
  const [filterStatus, setFilterStatus] = useState('')

  useEffect(() => {
    loadRecs()
  }, [filterStatus])

  const loadRecs = () => {
    setLoading(true)
    api.get('/recommendations', { params: filterStatus ? { status: filterStatus } : {} })
      .then(r => setRecs(r.data.items || []))
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  const handleGenerate = async () => {
    setGenerating(true)
    setGenResult(null)
    try {
      const result = await api.post('/recommendations/generate', null, {
        params: { dry_run: dryRun, limit: 20 }
      })
      setGenResult(result.data)
      if (!dryRun) loadRecs()
    } catch (e) {
      setGenResult({ error: 'Generation failed' })
    }
    setGenerating(false)
  }

  const handleAction = async (id: number, action: 'approve' | 'reject') => {
    await api.post(`/recommendations/${id}/${action}`)
    loadRecs()
  }

  const handleFeedback = async (id: number, feedback: string) => {
    await api.post(`/recommendations/${id}/feedback`, { feedback })
  }

  const scoreColor = (score: number) => {
    if (score >= 0.7) return 'badge-success'
    if (score >= 0.4) return 'badge-info'
    return 'badge-warning'
  }

  return (
    <div className="page">
      <div className="page-header">
        <h1>Recommendations</h1>
        <div className="actions">
          <label className="inline">
            <input type="checkbox" checked={dryRun} onChange={e => setDryRun(e.target.checked)} />
            Dry Run
          </label>
          <button className="btn-primary" onClick={handleGenerate} disabled={generating}>
            {generating ? 'Generating...' : '⚡ Generate'}
          </button>
        </div>
      </div>

      {genResult && (
        <div className="card" style={{ marginBottom: 16 }}>
          {genResult.error ? (
            <p style={{ color: 'var(--accent-error)' }}>{genResult.error}</p>
          ) : (
            <>
              <strong>Generation Complete</strong>
              <p className="text-muted">
                {genResult.count || 0} recommendations {genResult.dry_run ? 'previewed (dry run)' : 'saved'}
                {genResult.taste_summary && ` · ${genResult.taste_summary.total_watched} items watched`}
                {genResult.taste_summary?.mood && ` · Mood: ${genResult.taste_summary.mood}`}
              </p>
              {genResult.taste_summary?.top_genres && (
                <p className="text-muted">Top genres: {genResult.taste_summary.top_genres.join(', ')}</p>
              )}
            </>
          )}
        </div>
      )}

      <div className="filters">
        <select value={filterStatus} onChange={e => setFilterStatus(e.target.value)}>
          <option value="">All Statuses</option>
          <option value="pending">Pending</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
          <option value="requested">Requested</option>
          <option value="downloaded">Downloaded</option>
          <option value="watched">Watched</option>
        </select>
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
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <h3>{rec.title}</h3>
                <span className={`badge ${scoreColor(rec.total_score)}`}>
                  {(rec.total_score * 100).toFixed(0)}%
                </span>
              </div>
              <p className="text-muted">{rec.overview?.slice(0, 150)}{rec.overview?.length > 150 ? '...' : ''}</p>
              <div className="badge-info badge">{rec.status}</div>
              {rec.llm_reason && <div className="llm-reason">🤖 {rec.llm_reason}</div>}
              <div className="score-breakdown">
                {Object.entries(rec.score_breakdown || {}).filter(([k]) => k !== 'total').map(([key, val]) => (
                  <div key={key} className="score-item">
                    <span>{key.replace(/_/g, ' ')}</span>
                    <span>{(val * 100).toFixed(0)}%</span>
                  </div>
                ))}
              </div>
              {rec.influenced_by && rec.influenced_by.length > 0 && (
                <details>
                  <summary className="text-muted">Influenced by ({rec.influenced_by.length})</summary>
                  <div className="score-breakdown">
                    {rec.influenced_by.map((inf, i) => (
                      <div key={i} className="score-item">
                        <span>{inf.type === 'genre_match' ? `Genre: ${inf.genre}` : `Actor: ${inf.actor}`}</span>
                        <span>{(inf.affinity * 100).toFixed(0)}%</span>
                      </div>
                    ))}
                  </div>
                </details>
              )}
              <div className="rec-actions">
                <button className="btn-primary btn-sm" onClick={() => handleAction(rec.id, 'approve')}>✓ Approve</button>
                <button className="btn-secondary btn-sm" onClick={() => handleAction(rec.id, 'reject')}>✗ Reject</button>
              </div>
              <div className="rec-actions">
                <button className="btn-sm btn-secondary" onClick={() => handleFeedback(rec.id, 'like')}>👍</button>
                <button className="btn-sm btn-secondary" onClick={() => handleFeedback(rec.id, 'dislike')}>👎</button>
                <button className="btn-sm btn-secondary" onClick={() => handleFeedback(rec.id, 'notinterested')}>🚫</button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
