import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import client from '../api/client.js'

export default function Signup() {
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    student_id: '',
    phone: '',
    campus_zone: '',
  })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  function update(key, value) {
    setForm((f) => ({ ...f, [key]: value }))
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await client.post('/auth/signup', form)
      navigate('/login')
    } catch (err) {
      const detail = err.response?.data?.detail
      setError(Array.isArray(detail) ? detail[0]?.msg : detail || 'Registration failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-md mx-auto mt-8 fm-card p-8 space-y-6">
      <div>
        <span className="font-mono text-xs font-semibold text-brand-600 uppercase tracking-wider">Create Account</span>
        <h1 className="font-display text-2xl font-bold text-navy-900 mt-1">Join FindMate</h1>
        <p className="text-sm text-slate-500 mt-1">
          Submit lost or found reports and let FindMate&apos;s autonomous agents investigate.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-3.5">
        <input
          required
          placeholder="Full name"
          value={form.full_name}
          onChange={(e) => update('full_name', e.target.value)}
          className="fm-input"
        />
        <input
          required
          type="email"
          placeholder="Email address (e.g. alex@university.edu)"
          value={form.email}
          onChange={(e) => update('email', e.target.value)}
          className="fm-input"
        />
        <div className="grid grid-cols-2 gap-3">
          <input
            placeholder="Student / ID (optional)"
            value={form.student_id}
            onChange={(e) => update('student_id', e.target.value)}
            className="fm-input"
          />
          <input
            placeholder="Phone (optional)"
            value={form.phone}
            onChange={(e) => update('phone', e.target.value)}
            className="fm-input"
          />
        </div>
        <input
          placeholder="Primary campus / area (optional)"
          value={form.campus_zone}
          onChange={(e) => update('campus_zone', e.target.value)}
          className="fm-input"
        />
        <input
          required
          type="password"
          minLength={6}
          placeholder="Password (min 6 characters)"
          value={form.password}
          onChange={(e) => update('password', e.target.value)}
          className="fm-input"
        />

        {error && (
          <div className="rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-xs text-rose-700 font-medium">
            {error}
          </div>
        )}

        <button disabled={loading} className="fm-btn-primary w-full py-2.5">
          {loading ? 'Creating account…' : 'Create account'}
        </button>
      </form>

      <div className="pt-4 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
        <span>Already have an account?</span>
        <Link to="/login" className="font-semibold text-brand-600 hover:text-brand-700">
          Sign in →
        </Link>
      </div>
    </div>
  )
}
