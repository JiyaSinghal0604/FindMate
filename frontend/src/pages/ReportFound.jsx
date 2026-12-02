import { useState } from 'react'
import { Link } from 'react-router-dom'
import client from '../api/client.js'
import { useAuth } from '../context/AuthContext.jsx'

const CATEGORIES = [
  'ID Card',
  'Wallet',
  'Calculator',
  'Earbuds',
  'Water Bottle',
  'Laptop',
  'Phone',
  'Keys',
  'Backpack',
  'Glasses',
  'Watch',
  'Other',
]

export default function ReportFound() {
  const { user } = useAuth()
  const [form, setForm] = useState({
    item_name: '',
    category: '',
    description: '',
    brand: '',
    color: '',
    date_found: '',
    time_found: '',
    location_found: '',
    private_details: '',
  })
  const [image, setImage] = useState(null)
  const [preview, setPreview] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)

  function update(key, value) {
    setForm((f) => ({ ...f, [key]: value }))
  }

  function handleFile(file) {
    setImage(file || null)
    setPreview(file ? URL.createObjectURL(file) : null)
  }

  async function handleSubmit(e) {
    e.preventDefault()
    if (submitting || !user) return
    setError('')
    setSubmitting(true)
    try {
      const data = new FormData()
      Object.entries(form).forEach(([k, v]) => data.append(k, v))
      if (image) data.append('image', image)
      const res = await client.post('/items/found', data, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setResult(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to submit found report.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6 pb-12">
      <div>
        <span className="font-mono text-xs font-semibold text-violet-600 uppercase tracking-wider">Found Item Intake</span>
        <h1 className="font-display text-3xl font-bold text-navy-900 mt-1">Report a Found Item</h1>
        <p className="text-sm text-slate-600 mt-1">
          Include private identifying details only the true owner would recognize — FindMate uses them for secure challenge questions.
        </p>
      </div>

      {!user && (
        <div className="rounded-2xl bg-navy-900 text-white p-5 flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="font-semibold text-sm">Sign in required to submit a found item report</p>
            <p className="text-xs text-slate-300 mt-0.5">
              Finder contact details stay protected until ownership verification and admin approval complete.
            </p>
          </div>
          <div className="flex gap-2">
            <Link to="/login" className="fm-btn-primary text-xs py-2 px-3.5">Log in</Link>
            <Link to="/signup" className="px-3.5 py-2 rounded-xl bg-white/10 text-xs font-medium hover:bg-white/20">Sign up</Link>
          </div>
        </div>
      )}

      {result && (
        <div className="fm-card border-emerald-500/40 bg-emerald-50/40 p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="font-mono text-xs font-semibold text-emerald-700">
                Investigation #{result.investigation_id} · Stage: {result.investigation_stage}
              </p>
              <h2 className="font-display text-xl font-bold text-navy-900 mt-0.5">
                Found report logged ({result.matches_found} potential owner match{result.matches_found === 1 ? '' : 'es'})
              </h2>
            </div>
            <span className="font-mono text-sm font-bold text-navy-900 bg-white px-3 py-1 rounded-xl border border-slate-200">
              Completeness {Math.round(result.completeness_score * 100)}%
            </span>
          </div>

          <div className="flex flex-wrap gap-3">
            <Link to={`/agents?investigationId=${result.investigation_id}`} className="fm-btn-primary text-xs">
              Inspect Agent Execution Trace
            </Link>
            <Link to="/matches" className="fm-btn-secondary text-xs">View Potential Matches</Link>
            <Link to="/my-found" className="fm-btn-secondary text-xs">Go to My Found Reports</Link>
          </div>
        </div>
      )}

      <form onSubmit={handleSubmit} className="fm-card p-6 sm:p-8 space-y-5">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Item Name *</label>
            <input
              required
              placeholder="e.g. Black Leather Wallet"
              value={form.item_name}
              onChange={(e) => update('item_name', e.target.value)}
              className="fm-input"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Category (blank = AI infers)</label>
            <select
              value={form.category}
              onChange={(e) => update('category', e.target.value)}
              className="fm-input"
            >
              <option value="">Auto-detect or choose…</option>
              {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Public Description</label>
          <textarea
            rows={3}
            placeholder="General visible appearance without giving away hidden verification secrets…"
            value={form.description}
            onChange={(e) => update('description', e.target.value)}
            className="fm-input"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Colour</label>
            <input
              placeholder="e.g. Black"
              value={form.color}
              onChange={(e) => update('color', e.target.value)}
              className="fm-input"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Brand</label>
            <input
              placeholder="e.g. Fossil"
              value={form.brand}
              onChange={(e) => update('brand', e.target.value)}
              className="fm-input"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Location Found</label>
            <input
              placeholder="e.g. Student Union cafeteria"
              value={form.location_found}
              onChange={(e) => update('location_found', e.target.value)}
              className="fm-input"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Date Found</label>
            <input
              type="date"
              value={form.date_found}
              onChange={(e) => update('date_found', e.target.value)}
              className="fm-input"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Time Found</label>
            <input
              type="time"
              value={form.time_found}
              onChange={(e) => update('time_found', e.target.value)}
              className="fm-input"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">
            Private Identifying Details for Ownership Verification <span className="text-brand-600 font-normal">(recommended)</span>
          </label>
          <input
            placeholder="e.g. Yellow rocket sticker on bottom, green metro card inside, engraved initials"
            value={form.private_details}
            onChange={(e) => update('private_details', e.target.value)}
            className="fm-input"
          />
          <p className="text-[11px] text-slate-400 mt-1">
            Never shown to claimants. Used strictly by OwnershipVerificationAgent &amp; Admins.
          </p>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Optional Photograph</label>
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            onChange={(e) => handleFile(e.target.files?.[0])}
            className="block text-xs text-slate-600 file:mr-3 file:py-2 file:px-4 file:rounded-xl file:border-0 file:text-xs file:font-semibold file:bg-violet-50 file:text-violet-700 hover:file:bg-violet-100"
          />
          {preview && (
            <img src={preview} alt="Preview" className="mt-3 w-28 h-28 object-cover rounded-xl border border-slate-200" />
          )}
        </div>

        {error && (
          <div className="rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-xs text-rose-700 font-medium">
            {error}
          </div>
        )}

        <button disabled={submitting || !user} className="fm-btn-primary w-full py-3">
          {submitting ? 'Investigating Found Item…' : user ? 'Submit Found Report & Start Investigation' : 'Sign in above to submit'}
        </button>
      </form>
    </div>
  )
}
