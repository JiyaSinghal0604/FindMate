import { useState } from 'react'
import { Link } from 'react-router-dom'
import client from '../api/client.js'
import StatusBadge from './StatusBadge.jsx'

export default function ItemCard({ item, onUpdated }) {
  const [clarifying, setClarifying] = useState(false)
  const [form, setForm] = useState({
    description: item.description || '',
    color: item.color || '',
    brand: item.brand || '',
    location: item.location || '',
    private_details: item.private_details || '',
  })
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')

  const completenessPct = Math.round((item.completeness_score || 0) * 100)
  const needsInfo = (item.conflicts?.length > 0) || completenessPct < 45

  async function handleClarify(e) {
    e.preventDefault()
    setBusy(true)
    setMsg('')
    try {
      const res = await client.patch(`/items/${item.report_type}/${item.id}/clarify`, form)
      setClarifying(false)
      setMsg(`Updated & re-investigated (${res.data.matches_found} match(es)).`)
      if (onUpdated) onUpdated()
    } catch (err) {
      setMsg(err.response?.data?.detail || 'Update failed')
    } finally {
      setBusy(false)
    }
  }

  async function handleReinvestigate() {
    setBusy(true)
    setMsg('')
    try {
      const res = await client.post(`/items/${item.report_type}/${item.id}/reinvestigate`)
      setMsg(`Investigation #${res.data.investigation_id} completed (${res.data.matches_found} match(es)).`)
      if (onUpdated) onUpdated()
    } catch (err) {
      setMsg(err.response?.data?.detail || 'Re-investigation failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="fm-card p-5 space-y-4">
      <div className="flex items-start gap-4">
        {item.image_path ? (
          <img
            src={`/api/${item.image_path}`}
            alt={item.item_name}
            className="w-20 h-20 object-cover rounded-xl border border-slate-200 shrink-0"
          />
        ) : (
          <div className="w-20 h-20 rounded-xl bg-slate-100 border border-dashed border-slate-300 flex flex-col items-center justify-center text-[11px] text-slate-400 shrink-0">
            <span>No Photo</span>
          </div>
        )}

        <div className="flex-1 min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-display font-bold text-navy-900 truncate">{item.item_name}</h3>
            <div className="flex items-center gap-2">
              <StatusBadge status={item.status} />
              {item.is_suspicious && (
                <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200">
                  Flagged
                </span>
              )}
            </div>
          </div>

          <p className="text-sm text-slate-600 mt-1">{item.description || 'No description provided'}</p>

          <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500 mt-2">
            <span>Category: <strong className="text-slate-700">{item.category || 'Other'}</strong></span>
            {item.color && <span>Color: <strong className="text-slate-700">{item.color}</strong></span>}
            {item.brand && <span>Brand: <strong className="text-slate-700">{item.brand}</strong></span>}
            {item.location && <span>Location: <strong className="text-slate-700">{item.location}</strong></span>}
            {item.event_date && <span>Date: <strong className="text-slate-700">{item.event_date}</strong></span>}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-slate-100 text-xs">
        <div>
          <div className="flex items-center justify-between mb-1">
            <span className="text-slate-500 font-medium">Report Signal Completeness</span>
            <span className="font-mono font-semibold text-navy-900">{completenessPct}%</span>
          </div>
          <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
            <div
              className={`h-full rounded-full ${completenessPct >= 65 ? 'bg-emerald-500' : completenessPct >= 45 ? 'bg-brand-500' : 'bg-amber-500'}`}
              style={{ width: `${completenessPct}%` }}
            />
          </div>
        </div>

        <div className="flex items-center justify-between sm:justify-end gap-2">
          {item.investigation_id && (
            <Link
              to={`/agents?investigationId=${item.investigation_id}`}
              className="px-2.5 py-1.5 rounded-lg bg-slate-100 text-slate-700 font-medium hover:bg-brand-50 hover:text-brand-700 transition"
            >
              Trace #{item.investigation_id} ({item.investigation_stage || 'DONE'})
            </Link>
          )}
          <button
            onClick={handleReinvestigate}
            disabled={busy}
            className="px-2.5 py-1.5 rounded-lg border border-slate-200 text-slate-700 font-medium hover:bg-slate-50 disabled:opacity-50"
          >
            {busy ? 'Running…' : 'Re-investigate'}
          </button>
          <button
            onClick={() => setClarifying((v) => !v)}
            className="px-2.5 py-1.5 rounded-lg bg-brand-50 text-brand-700 font-medium hover:bg-brand-100"
          >
            {clarifying ? 'Cancel' : needsInfo ? 'Clarify Details' : 'Edit Details'}
          </button>
        </div>
      </div>

      {(item.conflicts?.length > 0 || item.clarification_prompts?.length > 0) && (
        <div className="rounded-xl bg-amber-50/80 border border-amber-200/80 p-3 space-y-1 text-xs text-amber-900">
          {item.conflicts?.map((c, idx) => (
            <p key={idx} className="font-semibold">Conflict detected: {c}</p>
          ))}
          {item.clarification_prompts?.slice(0, 2).map((p, idx) => (
            <p key={idx}>Agent suggestion: {p}</p>
          ))}
        </div>
      )}

      {msg && <p className="text-xs font-medium text-brand-700">{msg}</p>}

      {clarifying && (
        <form onSubmit={handleClarify} className="bg-slate-50 rounded-xl p-4 space-y-3 border border-slate-200">
          <p className="text-xs font-semibold text-navy-900">Provide Clarification & Re-run Investigation</p>
          <textarea
            rows={2}
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            placeholder="Updated description"
            className="fm-input text-xs"
          />
          <div className="grid grid-cols-3 gap-2">
            <input
              value={form.color}
              onChange={(e) => setForm({ ...form, color: e.target.value })}
              placeholder="Color"
              className="fm-input text-xs"
            />
            <input
              value={form.brand}
              onChange={(e) => setForm({ ...form, brand: e.target.value })}
              placeholder="Brand"
              className="fm-input text-xs"
            />
            <input
              value={form.location}
              onChange={(e) => setForm({ ...form, location: e.target.value })}
              placeholder="Location"
              className="fm-input text-xs"
            />
          </div>
          <input
            value={form.private_details}
            onChange={(e) => setForm({ ...form, private_details: e.target.value })}
            placeholder="Private identifying details (never public)"
            className="fm-input text-xs"
          />
          <button disabled={busy} className="fm-btn-primary text-xs py-2">
            {busy ? 'Re-investigating…' : 'Save & Re-investigate'}
          </button>
        </form>
      )}
    </div>
  )
}
