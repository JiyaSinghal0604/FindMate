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

export default function ReportLost() {
  const { user } = useAuth()
  const [form, setForm] = useState({
    item_name: '',
    category: '',
    description: '',
    brand: '',
    color: '',
    date_lost: '',
    time_lost: '',
    location_lost: '',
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
      const res = await client.post('/items/lost', data, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setResult(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to submit lost report.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6 pb-12">
      <div>
        <span className="font-mono text-xs font-semibold text-brand-600 uppercase tracking-wider">Lost Item Intake</span>
        <h1 className="font-display text-3xl font-bold text-navy-900 mt-1">Report a Lost Item</h1>
        <p className="text-sm text-slate-600 mt-1">
          FindMate&apos;s Report Understanding Agent will structure your report and launch an autonomous investigation.
        </p>
      </div>

      {!user && (
        <div className="rounded-2xl bg-navy-900 text-white p-5 flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="font-semibold text-sm">Sign in required to submit &amp; track your investigation</p>
            <p className="text-xs text-slate-300 mt-0.5">
              Reports are linked privately to your account so only you can view matches and verify ownership.
            </p>
          </div>
          <div className="flex gap-2">
            <Link to="/login" className="fm-btn-primary text-xs py-2 px-3.5">Log in</Link>
            <Link to="/signup" className="px-3.5 py-2 rounded-xl bg-white/10 text-xs font-medium hover:bg-white/20">Sign up</Link>
          </div>
        </div>
      )}

      {result && (
        <div className="fm-card border-brand-500/40 bg-brand-50/40 p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="font-mono text-xs font-semibold text-brand-700">
                Investigation #{result.investigation_id} · Stage: {result.investigation_stage}
              </p>
              <h2 className="font-display text-xl font-bold text-navy-900 mt-0.5">
                Report submitted &amp; investigated ({result.matches_found} candidate match{result.matches_found === 1 ? '' : 'es'})
              </h2>
            </div>
            <span className="font-mono text-sm font-bold text-navy-900 bg-white px-3 py-1 rounded-xl border border-slate-200">
              Completeness {Math.round(result.completeness_score * 100)}%
            </span>
          </div>

          {result.conflicts?.length > 0 && (
            <div className="rounded-xl bg-amber-50 border border-amber-200 p-3 text-xs text-amber-900">
              <p className="font-semibold">Conflicts detected by Report Understanding Agent:</p>
              <ul className="list-disc list-inside mt-1">
                {result.conflicts.map((c, i) => <li key={i}>{c}</li>)}
              </ul>
            </div>
          )}

          {result.clarification_prompts?.length > 0 && (
            <div className="rounded-xl bg-white border border-slate-200 p-3 text-xs text-slate-700">
              <p className="font-semibold text-navy-900">Clarification tips:</p>
              <ul className="list-disc list-inside mt-1">
                {result.clarification_prompts.map((p, i) => <li key={i}>{p}</li>)}
              </ul>
            </div>
          )}

          <div className="flex flex-wrap gap-3">
            <Link to={`/agents?investigationId=${result.investigation_id}`} className="fm-btn-primary text-xs">
              Inspect Agent Execution Trace
            </Link>
            <Link to="/matches" className="fm-btn-secondary text-xs">View Potential Matches</Link>
            <Link to="/my-lost" className="fm-btn-secondary text-xs">Go to My Lost Reports</Link>
          </div>
        </div>
      )}

      <form onSubmit={handleSubmit} className="fm-card p-6 sm:p-8 space-y-5">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Item Name *</label>
            <input
              required
              placeholder="e.g. Blue Hydro Flask Bottle"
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
            placeholder="Describe appearance, condition, markings, or context where it went missing…"
            value={form.description}
            onChange={(e) => update('description', e.target.value)}
            className="fm-input"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Colour</label>
            <input
              placeholder="e.g. Navy blue"
              value={form.color}
              onChange={(e) => update('color', e.target.value)}
              className="fm-input"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Brand</label>
            <input
              placeholder="e.g. Hydro Flask"
              value={form.brand}
              onChange={(e) => update('brand', e.target.value)}
              className="fm-input"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Location Lost</label>
            <input
              placeholder="e.g. Central Library, 2nd floor"
              value={form.location_lost}
              onChange={(e) => update('location_lost', e.target.value)}
              className="fm-input"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Approximate Date Lost</label>
            <input
              type="date"
              value={form.date_lost}
              onChange={(e) => update('date_lost', e.target.value)}
              className="fm-input"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Approximate Time Lost</label>
            <input
              type="time"
              value={form.time_lost}
              onChange={(e) => update('time_lost', e.target.value)}
              className="fm-input"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">
            Private Identifying Details <span className="text-slate-400 font-normal">(hidden from public &amp; other users)</span>
          </label>
          <input
            placeholder="e.g. Small scratch near bottom, initials J.K. engraved, specific sticker or card inside"
            value={form.private_details}
            onChange={(e) => update('private_details', e.target.value)}
            className="fm-input"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">
            Optional Photograph <span className="text-slate-400 font-normal">(if omitted, agent adapts strategy)</span>
          </label>
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            onChange={(e) => handleFile(e.target.files?.[0])}
            className="block text-xs text-slate-600 file:mr-3 file:py-2 file:px-4 file:rounded-xl file:border-0 file:text-xs file:font-semibold file:bg-brand-50 file:text-brand-700 hover:file:bg-brand-100"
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
          {submitting ? 'Investigating Report…' : user ? 'Submit Lost Report & Start Investigation' : 'Sign in above to submit'}
        </button>
      </form>
    </div>
  )
}
