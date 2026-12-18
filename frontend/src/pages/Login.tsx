import { useState } from 'react'

export default function Login() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')

  const handleLogin = async () => {
    // Login implementation in Stage 2
    localStorage.setItem('media-scout-user', username)
  }

  return (
    <div className="login-page">
      <div className="card login-card">
        <h1>🎬 MediaScout</h1>
        <h3>Sign In</h3>
        <label>Username</label>
        <input value={username} onChange={e => setUsername(e.target.value)} />
        <label>Password</label>
        <input type="password" value={password} onChange={e => setPassword(e.target.value)} />
        <button className="btn-primary" onClick={handleLogin}>Sign In</button>
      </div>
    </div>
  )
}
