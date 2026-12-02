import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import client from '../api/client.js'
import StatusBadge from '../components/StatusBadge.jsx'

export default function AdminVerifications() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)

  function load() {
    setLoading(true)
    client
      .get('/admin/verifications')
      .then((r) => setItems(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(load, [])

  return (
    <div className="space-y-6 pb-12">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold text-navy-900">Verification Review</h1>
          <p className="text-sm text-slate-500">
            Audit generated challenge questions, protected ground truth, and claimant grading outcomes.
          </p>
        </div>
        <Link to="/admin/handovers" className="fm-btn-primary text-xs">Go to Handover Approval</Link>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading verifications…</p>
      ) : items.length === 0 ? (
        <div className="fm-card p-8 text-sm text-slate-500">No verification sessions recorded yet.</div>
      ) : (
        <div className="space-y-4">
          {items.map((entry) => (
            <div key={entry.match.id} className="fm-card p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono text-xs text-slate-500">Match #{entry.match.id}</span>
                  <h3 className="font-display font-bold text-lg text-navy-900">
                    {entry.match.lost_item?.item_name} ↔ {entry.match.found_item?.item_name}
                  </h3>
                </div>
                <StatusBadge status={entry.match.status} />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                  <p className="font-semibold text-navy-900">Finder Protected Details</p>
                  <p className="text-slate-600 mt-1">{entry.found_private_details || 'None supplied'}</p>
                </div>
                <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                  <p className="font-semibold text-navy-900">Owner Protected Details</p>
                  <p className="text-slate-600 mt-1">{entry.lost_private_details || 'None supplied'}</p>
                </div>
              </div>

              <div className="space-y-2.5">
                {entry.questions.map((q, idx) => (
                  <div key={q.id} className="rounded-xl border border-slate-200 p-3.5 text-xs space-y-1.5">
                    <p className="font-semibold text-navy-900">Q{idx + 1}: {q.question}</p>
                    <p className="text-slate-500">Protected Ground Truth: <strong className="text-slate-800">{q.ground_truth_hint}</strong></p>
                    {q.attempts.length === 0 ? (
                      <p className="text-slate-400 italic">No claimant answer submitted yet.</p>
                    ) : (
                      q.attempts.map((a) => (
                        <div key={a.id} className="rounded-lg bg-slate-50 p-2 border border-slate-200/70">
                          <span className={a.is_correct ? 'text-emerald-700 font-semibold' : 'text-rose-700 font-semibold'}>
                            {a.is_correct ? '✔ PASS' : '✘ FAIL'}
                          </span>{' '}
                          — Claimant: &ldquo;{a.submitted_answer}&rdquo; ({a.grading_method}, conf={Math.round((a.ai_confidence || 0) * 100)}%)
                          <p className="text-slate-500 mt-0.5">{a.explanation}</p>
                        </div>
                      ))
                    )}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
