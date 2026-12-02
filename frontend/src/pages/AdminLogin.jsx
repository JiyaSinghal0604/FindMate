import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import client from '../api/client.js'
import { useAuth } from '../context/AuthContext.jsx'

export default function AdminLogin() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const { loginSession } = useAuth()
  const navigate = useNavigate()

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const form = new URLSearchParams()
      form.append('username', email)
      form.append('password', password)
      const res = await client.post('/auth/admin-login', form, {
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      })
      loginSession(res.data.access_token, res.data.user)
      navigate('/admin')
    } catch (err) {
      setError(err.response?.data?.detail || 'Administrator authentication failed.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-md mx-auto mt-10 fm-card-dark p-8 space-y-6 shadow-xl">
      <div>
        <span className="font-mono text-xs font-semibold text-violet-300 uppercase tracking-wider">
          Restricted Access
        </span>
        <h1 className="font-display text-2xl font-bold text-white mt-1">Administrator Portal Login</h1>
        <p className="text-sm text-slate-300 mt-1">
          Sign in with an administrator account to review verification claims and approve item handovers.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-1">Administrator Email</label>
          <input
            type="email"
            required
            placeholder="admin@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="fm-input"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-1">Password</label>
          <input
            type="password"
            required
            placeholder="Administrator password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="fm-input"
          />
        </div>

        {error && (
          <div className="rounded-xl bg-rose-950/70 border border-rose-500/50 px-3.5 py-2.5 text-xs text-rose-200 font-medium">
            {error}
          </div>
        )}

        <button disabled={loading} className="fm-btn-primary w-full py-2.5">
          {loading ? 'Verifying Admin Role…' : 'Sign in to Admin Console'}
        </button>
      </form>

      <div className="pt-4 border-t border-white/10 flex items-center justify-between text-xs text-slate-400">
        <span>Standard user?</span>
        <Link to="/login" className="font-semibold text-indigo-300 hover:text-white">
          Go to User Login →
        </Link>
      </div>
    </div>
  )
}
