import { useState, useEffect } from 'react'
import api from '../hooks/useApi'
import type { SetupStatus } from '../types'

const STEPS = [
  { id: 'plex', label: 'Plex', icon: '📺' },
  { id: 'overseerr', label: 'Overseerr', icon: '📤' },
  { id: 'arrs', label: 'Radarr/Sonarr', icon: '🎬' },
  { id: 'tmdb', label: 'TMDb', icon: '🎭' },
  { id: 'llm', label: 'LLM (Optional)', icon: '🤖' },
  { id: 'admin', label: 'Admin Account', icon: '🔐' },
]

export default function SetupWizard() {
  const [currentStep, setCurrentStep] = useState(0)
  const [setupStatus, setSetupStatus] = useState<SetupStatus | null>(null)
  const [forms, setForms] = useState({
    plex: { url: '', token: '', media_server: 'plex' },
    overseerr: { url: '', api_key: '' },
    arrs: { radarr_url: '', radarr_api_key: '', sonarr_url: '', sonarr_api_key: '' },
    tmdb: { api_key: '' },
    llm: { provider: 'openai_compatible', endpoint: '', api_key: '', model: '', enabled: false },
    admin: { username: '', password: '' },
  })

  useEffect(() => {
    api.get('/setup/status').then(r => setSetupStatus(r.data)).catch(() => {})
  }, [])

  const handleNext = () => setCurrentStep(s => Math.min(s + 1, STEPS.length - 1))
  const handlePrev = () => setCurrentStep(s => Math.max(s - 1, 0))

  const handleSubmit = async (step: string) => {
    const formData = forms[step as keyof typeof forms]
    await api.post(`/setup/${step}`, formData)
    handleNext()
  }

  return (
    <div className="setup-wizard">
      <div className="setup-header">
        <h1>🎬 MediaScout Setup</h1>
        <p>Configure your media stack to get started.</p>
      </div>
      <div className="setup-steps">
        {STEPS.map((step, i) => (
          <div key={step.id} className={`step ${i === currentStep ? 'active' : ''} ${i < currentStep ? 'done' : ''}`}>
            <span className="step-icon">{step.icon}</span>
            <span className="step-label">{step.label}</span>
          </div>
        ))}
      </div>
      <div className="setup-content">
        {currentStep === 0 && (
          <div className="card">
            <h3>Plex Configuration</h3>
            <label>Media Server</label>
            <select value={forms.plex.media_server} onChange={e => setForms({...forms, plex: {...forms.plex, media_server: e.target.value}})}>
              <option value="plex">Plex</option>
            </select>
            <label>Plex URL</label>
            <input placeholder="http://your-plex:32400" value={forms.plex.url}
              onChange={e => setForms({...forms, plex: {...forms.plex, url: e.target.value}})} />
            <label>Plex Token</label>
            <input type="password" placeholder="Plex authentication token" value={forms.plex.token}
              onChange={e => setForms({...forms, plex: {...forms.plex, token: e.target.value}})} />
            <p className="text-muted">You can also use OAuth flow (coming soon).</p>
            <button className="btn-primary" onClick={() => handleSubmit('plex')}>Save & Next</button>
          </div>
        )}
        {currentStep === 1 && (
          <div className="card">
            <h3>Overseerr Configuration</h3>
            <label>Overseerr URL</label>
            <input placeholder="http://your-overseerr:5055" value={forms.overseerr.url}
              onChange={e => setForms({...forms, overseerr: {...forms.overseerr, url: e.target.value}})} />
            <label>API Key</label>
            <input type="password" placeholder="Overseerr API key" value={forms.overseerr.api_key}
              onChange={e => setForms({...forms, overseerr: {...forms.overseerr, api_key: e.target.value}})} />
            <button className="btn-primary" onClick={() => handleSubmit('overseerr')}>Save & Next</button>
          </div>
        )}
        {currentStep === 2 && (
          <div className="card">
            <h3>Radarr & Sonarr</h3>
            <label>Radarr URL</label>
            <input placeholder="http://your-radarr:7878" value={forms.arrs.radarr_url}
              onChange={e => setForms({...forms, arrs: {...forms.arrs, radarr_url: e.target.value}})} />
            <label>Radarr API Key</label>
            <input type="password" placeholder="Radarr API key" value={forms.arrs.radarr_api_key}
              onChange={e => setForms({...forms, arrs: {...forms.arrs, radarr_api_key: e.target.value}})} />
            <label>Sonarr URL</label>
            <input placeholder="http://your-sonarr:8989" value={forms.arrs.sonarr_url}
              onChange={e => setForms({...forms, arrs: {...forms.arrs, sonarr_url: e.target.value}})} />
            <label>Sonarr API Key</label>
            <input type="password" placeholder="Sonarr API key" value={forms.arrs.sonarr_api_key}
              onChange={e => setForms({...forms, arrs: {...forms.arrs, sonarr_api_key: e.target.value}})} />
            <button className="btn-primary" onClick={() => handleSubmit('arrs')}>Save & Next</button>
          </div>
        )}
        {currentStep === 3 && (
          <div className="card">
            <h3>TMDb API Key</h3>
            <p className="text-muted">Get a free TMDb API key at themoviedb.org → Account → API.</p>
            <label>TMDb API Key</label>
            <input type="password" placeholder="Your TMDb API key" value={forms.tmdb.api_key}
              onChange={e => setForms({...forms, tmdb: {...forms.tmdb, api_key: e.target.value}})} />
            <button className="btn-primary" onClick={() => handleSubmit('tmdb')}>Save & Next</button>
          </div>
        )}
        {currentStep === 4 && (
          <div className="card">
            <h3>LLM Configuration (Optional)</h3>
            <p className="text-muted">Optional — enables AI-powered recommendations and explanations.</p>
            <label>Provider</label>
            <select value={forms.llm.provider} onChange={e => setForms({...forms, llm: {...forms.llm, provider: e.target.value}})}>
              <option value="openai_compatible">OpenAI-compatible (Ollama/vLLM/llama.cpp/LM Studio/OpenAI)</option>
              <option value="anthropic">Anthropic (Claude)</option>
              <option value="gemini">Google Gemini</option>
              <option value="none">None</option>
            </select>
            <label>Endpoint URL</label>
            <input placeholder="http://localhost:11434/v1 (Ollama) or https://api.openai.com/v1" value={forms.llm.endpoint}
              onChange={e => setForms({...forms, llm: {...forms.llm, endpoint: e.target.value}})} />
            <label>API Key</label>
            <input type="password" placeholder="API key (not needed for local Ollama)" value={forms.llm.api_key}
              onChange={e => setForms({...forms, llm: {...forms.llm, api_key: e.target.value}})} />
            <label>Model</label>
            <input placeholder="e.g. qwen3.5-122b, gpt-4o, claude-sonnet-4-20251022" value={forms.llm.model}
              onChange={e => setForms({...forms, llm: {...forms.llm, model: e.target.value}})} />
            <label>
              <input type="checkbox" checked={forms.llm.enabled}
                onChange={e => setForms({...forms, llm: {...forms.llm, enabled: e.target.checked}})} />
              Enable LLM
            </label>
            <button className="btn-primary" onClick={() => handleSubmit('llm')}>Save & Next</button>
          </div>
        )}
        {currentStep === 5 && (
          <div className="card">
            <h3>Create Admin Account</h3>
            <label>Username</label>
            <input value={forms.admin.username}
              onChange={e => setForms({...forms, admin: {...forms.admin, username: e.target.value}})} />
            <label>Password</label>
            <input type="password" value={forms.admin.password}
              onChange={e => setForms({...forms, admin: {...forms.admin, password: e.target.value}})} />
            <button className="btn-primary" onClick={() => handleSubmit('admin')}>Complete Setup</button>
          </div>
        )}
      </div>
      <div className="setup-nav">
        {currentStep > 0 && <button className="btn-secondary" onClick={handlePrev}>Back</button>}
      </div>
    </div>
  )
}
