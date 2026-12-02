import { useState } from 'react'
import client from '../api/client.js'
import { useAuth } from '../context/AuthContext.jsx'

export default function Profile() {
  const { user, refreshUser } = useAuth()
  const [form, setForm] = useState({
    full_name: user?.full_name || '',
    student_id: user?.student_id || '',
    phone: user?.phone || '',
    campus_zone: user?.campus_zone || '',
  })
  const [saved, setSaved] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleSave(e) {
    e.preventDefault()
    setBusy(true)
    setSaved('')
    try {
      await client.patch('/auth/profile', form)
      await refreshUser()
      setSaved('Profile updated successfully.')
    } catch {
      setSaved('Could not update profile.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="max-w-xl mx-auto space-y-6 pb-12">
      <div className="fm-card-dark p-6 flex items-center justify-between">
        <div>
          <p className="font-mono text-xs text-indigo-300 uppercase">Account Profile</p>
          <h1 className="font-display text-2xl font-bold mt-1">{user?.full_name}</h1>
          <p className="text-xs text-slate-300 mt-0.5">{user?.email}</p>
        </div>
        <span className="px-3 py-1 rounded-full bg-white/10 text-xs font-mono uppercase">
          Role: {user?.role}
        </span>
      </div>

      <form onSubmit={handleSave} className="fm-card p-6 space-y-4">
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Full Name</label>
          <input
            required
            value={form.full_name}
            onChange={(e) => setForm({ ...form, full_name: e.target.value })}
            className="fm-input"
          />
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Student / Member ID</label>
            <input
              value={form.student_id}
              onChange={(e) => setForm({ ...form, student_id: e.target.value })}
              className="fm-input"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Phone</label>
            <input
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
              className="fm-input"
            />
          </div>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Default Campus Zone</label>
          <input
            value={form.campus_zone}
            onChange={(e) => setForm({ ...form, campus_zone: e.target.value })}
            className="fm-input"
          />
        </div>
        {saved && <p className="text-xs font-semibold text-brand-600">{saved}</p>}
        <button disabled={busy} className="fm-btn-primary">
          {busy ? 'Saving…' : 'Save Changes'}
        </button>
      </form>
    </div>
  )
}
