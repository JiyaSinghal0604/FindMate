import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import client from '../api/client.js'
import { useAuth } from '../context/AuthContext.jsx'

export default function Login() {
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
      const res = await client.post('/auth/login', form, {
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      })
      loginSession(res.data.access_token, res.data.user)
      navigate(res.data.user.role === 'admin' ? '/admin' : '/dashboard')
    } catch (err) {
      setError(err.response?.data?.detail || 'Login failed. Check your credentials.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-md mx-auto mt-10 fm-card p-8 space-y-6">
      <div>
        <span className="font-mono text-xs font-semibold text-brand-600 uppercase tracking-wider">FindMate Access</span>
        <h1 className="font-display text-2xl font-bold text-navy-900 mt-1">Sign in to your account</h1>
        <p className="text-sm text-slate-500 mt-1">
          Track investigations, respond to ownership verification, or access the Admin Hub.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Email address</label>
          <input
            type="email"
            required
            placeholder="you@university.edu"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="fm-input"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Password</label>
          <input
            type="password"
            required
            placeholder="Enter password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="fm-input"
          />
        </div>

        {error && (
          <div className="rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-xs text-rose-700 font-medium">
            {error}
          </div>
        )}

        <button disabled={loading} className="fm-btn-primary w-full py-2.5">
          {loading ? 'Signing in…' : 'Sign in'}
        </button>
      </form>

      <div className="pt-4 border-t border-slate-100 space-y-2 text-xs text-slate-500">
        <div className="flex items-center justify-between">
          <span>New to FindMate?</span>
          <Link to="/signup" className="font-semibold text-brand-600 hover:text-brand-700">
            Create an account →
          </Link>
        </div>
        <div className="flex items-center justify-between pt-2 border-t border-slate-100">
          <span>Administrator?</span>
          <Link to="/admin/login" className="font-semibold text-violet-600 hover:text-violet-700">
            Sign in to Admin Portal →
          </Link>
        </div>
      </div>
    </div>
  )
}
