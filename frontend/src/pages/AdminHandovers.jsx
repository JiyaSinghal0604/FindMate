import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import client from '../api/client.js'
import StatusBadge from '../components/StatusBadge.jsx'

export default function AdminHandovers() {
  const [searchParams] = useSearchParams()
  const initialClaimId = searchParams.get('claimId')

  const [pending, setPending] = useState([])
  const [history, setHistory] = useState([])
  const [tab, setTab] = useState('pending')
  const [selected, setSelected] = useState(null)

  const [approveNotes, setApproveNotes] = useState('')
  const [rejectReason, setRejectReason] = useState('')
  const [extraQuestion, setExtraQuestion] = useState('')
  const [extraExpected, setExtraExpected] = useState('')
  const [extraNotes, setExtraNotes] = useState('')

  const [busy, setBusy] = useState(false)
  const [feedback, setFeedback] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  function load(preferId = null) {
    setLoading(true)
    client
      .get('/admin/handovers')
      .then((r) => {
        const pList = r.data.pending || []
        const hList = r.data.history || []
        setPending(pList)
        setHistory(hList)

        const targetId = preferId || initialClaimId || selected?.match?.id
        const all = [...pList, ...hList]
        const found = targetId ? all.find((x) => String(x.match.id) === String(targetId)) : null
        if (found) {
          setSelected(found)
        } else if (pList.length > 0) {
          setSelected(pList[0])
        } else if (hList.length > 0) {
          setSelected(hList[0])
        } else {
          setSelected(null)
        }
      })
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    load()
  }, [])

  async function handleApprove() {
    if (!selected) return
    setBusy(true)
    setError('')
    setFeedback('')
    try {
      await client.post(`/admin/matches/${selected.match.id}/approve`, {
        notes: approveNotes.trim() || 'Verified and approved by administrator.',
      })
      setApproveNotes('')
      setFeedback(`Claim #${selected.match.id} approved! Contact details unlocked for both parties.`)
      load(selected.match.id)
    } catch (err) {
      setError(err.response?.data?.detail || 'Approval failed.')
    } finally {
      setBusy(false)
    }
  }

  async function handleReject(e) {
    e.preventDefault()
    if (!selected) return
    if (!rejectReason.trim()) {
      setError('Please enter a rejection reason before rejecting.')
      return
    }
    setBusy(true)
    setError('')
    setFeedback('')
    try {
      await client.post(`/admin/matches/${selected.match.id}/reject`, {
        notes: rejectReason.trim(),
      })
      setRejectReason('')
      setFeedback(`Claim #${selected.match.id} rejected and logged in audit history.`)
      load(selected.match.id)
    } catch (err) {
      setError(err.response?.data?.detail || 'Rejection failed.')
    } finally {
      setBusy(false)
    }
  }

  async function handleRequestMoreVerification(e) {
    e.preventDefault()
    if (!selected) return
    if (!extraQuestion.trim() || !extraExpected.trim()) {
      setError('Provide both a follow-up question and expected answer hint.')
      return
    }
    setBusy(true)
    setError('')
    setFeedback('')
    try {
      await client.post(`/admin/matches/${selected.match.id}/request-verification`, {
        question: extraQuestion.trim(),
        expected_answer: extraExpected.trim(),
        notes: extraNotes.trim() || null,
      })
      setExtraQuestion('')
      setExtraExpected('')
      setExtraNotes('')
      setFeedback(`Additional verification requested for Claim #${selected.match.id}; claimant notified.`)
      load(selected.match.id)
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not request additional verification.')
    } finally {
      setBusy(false)
    }
  }

  const activeList = tab === 'pending' ? pending : history

  return (
    <div className="space-y-6 pb-12">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-navy-900">Handover Approvals &amp; Claim Review</h1>
          <p className="text-sm text-slate-500">
            Review verified claims, inspect matching reports &amp; private details, approve or reject handovers, or request additional verification.
          </p>
        </div>
        <Link to="/admin/audit" className="fm-btn-secondary text-xs">View Full Audit Trail</Link>
      </div>

      {/* Tabs */}
      <div className="flex gap-2">
        <button
          onClick={() => setTab('pending')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold border transition ${
            tab === 'pending'
              ? 'bg-navy-900 text-white border-navy-900'
              : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'
          }`}
        >
          Pending Handover Approvals ({pending.length})
        </button>
        <button
          onClick={() => setTab('history')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold border transition ${
            tab === 'history'
              ? 'bg-navy-900 text-white border-navy-900'
              : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'
          }`}
        >
          Approval History ({history.length})
        </button>
      </div>

      {feedback && (
        <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-3 text-xs font-semibold text-emerald-800">
          {feedback}
        </div>
      )}
      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-xs font-semibold text-rose-800">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-sm text-slate-500">Loading handover records…</p>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left Queue List */}
          <div className="space-y-3">
            {activeList.length === 0 ? (
              <div className="fm-card p-6 text-sm text-slate-500">
                {tab === 'pending'
                  ? 'No pending handover approvals right now. Claims appear here after passing ownership verification or escalation.'
                  : 'No approved or rejected handovers recorded yet.'}
              </div>
            ) : (
              activeList.map((entry) => (
                <button
                  key={entry.match.id}
                  onClick={() => {
                    setSelected(entry)
                    setError('')
                    setFeedback('')
                  }}
                  className={`w-full text-left fm-card p-4 space-y-1.5 transition ${
                    selected?.match?.id === entry.match.id
                      ? 'border-brand-500 ring-2 ring-brand-500/15'
                      : 'hover:border-slate-300'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-navy-900">Claim #{entry.match.id}</span>
                    <StatusBadge status={entry.match.status} />
                  </div>
                  <p className="font-display font-bold text-sm text-navy-900 truncate">
                    {entry.lost_item_full?.item_name} ↔ {entry.found_item_full?.item_name}
                  </p>
                  <p className="text-xs text-slate-500">
                    Claimant: <strong>{entry.claimant?.full_name || 'Unknown'}</strong>
                  </p>
                  <div className="flex items-center justify-between text-[11px] text-slate-400 pt-1">
                    <span>{Math.round(entry.match.confidence_score * 100)}% index</span>
                    <span>
                      {entry.match.created_at ? new Date(entry.match.created_at).toLocaleDateString() : ''}
                    </span>
                  </div>
                  {entry.reviewed_by_email && (
                    <p className="text-[11px] text-slate-500 font-mono">
                      Reviewed by {entry.reviewed_by_email}
                    </p>
                  )}
                </button>
              ))
            )}
          </div>

          {/* Right Detailed Claim Review */}
          <div className="lg:col-span-2">
            {!selected ? (
              <div className="fm-card p-8 text-sm text-slate-500">
                Select a claim from the queue to review verification answers, matching evidence, and handover actions.
              </div>
            ) : (
              <div className="fm-card p-6 space-y-6">
                <div className="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-slate-100">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs px-2 py-0.5 rounded bg-navy-900 text-white">
                        Claim #{selected.match.id}
                      </span>
                      <StatusBadge status={selected.match.status} />
                      <span className="font-mono text-xs font-semibold text-brand-700">
                        Hybrid Index: {Math.round(selected.match.confidence_score * 100)}%
                      </span>
                    </div>
                    <h2 className="font-display text-xl font-bold text-navy-900 mt-1.5">
                      {selected.lost_item_full?.item_name} ↔ {selected.found_item_full?.item_name}
                    </h2>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Submitted: {selected.match.created_at ? new Date(selected.match.created_at).toLocaleString() : 'N/A'}
                    </p>
                  </div>
                </div>

                {/* Parties */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div className="rounded-xl bg-slate-50 border border-slate-200 p-3.5 space-y-1">
                    <p className="font-semibold text-navy-900 uppercase tracking-wider text-[10px]">Claimant (Lost Reporter)</p>
                    <p className="font-bold text-sm text-navy-900">{selected.claimant?.full_name}</p>
                    <p className="text-slate-600">{selected.claimant?.email}</p>
                    {selected.claimant?.student_id && <p className="text-slate-500">ID: {selected.claimant.student_id}</p>}
                    {selected.claimant?.phone && <p className="text-slate-500">Phone: {selected.claimant.phone}</p>}
                  </div>
                  <div className="rounded-xl bg-slate-50 border border-slate-200 p-3.5 space-y-1">
                    <p className="font-semibold text-navy-900 uppercase tracking-wider text-[10px]">Finder (Found Reporter)</p>
                    <p className="font-bold text-sm text-navy-900">{selected.finder?.full_name}</p>
                    <p className="text-slate-600">{selected.finder?.email}</p>
                    {selected.finder?.student_id && <p className="text-slate-500">ID: {selected.finder.student_id}</p>}
                    {selected.finder?.phone && <p className="text-slate-500">Phone: {selected.finder.phone}</p>}
                  </div>
                </div>

                {/* Lost & Found Reports Comparison */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                  <div className="rounded-xl border border-amber-200 bg-amber-50/40 p-4 space-y-1.5">
                    <p className="font-mono font-bold text-amber-900 uppercase">Lost Report #{selected.lost_item_full?.id}</p>
                    <p><strong>Item:</strong> {selected.lost_item_full?.item_name}</p>
                    <p><strong>Category / Brand / Color:</strong> {selected.lost_item_full?.category || '—'} / {selected.lost_item_full?.brand || '—'} / {selected.lost_item_full?.color || '—'}</p>
                    <p><strong>Location / Date:</strong> {selected.lost_item_full?.location || '—'} ({selected.lost_item_full?.event_date || '—'})</p>
                    <p><strong>Description:</strong> {selected.lost_item_full?.description || '—'}</p>
                    <p className="pt-1 text-amber-950"><strong>Private Details:</strong> {selected.lost_item_full?.private_details || 'None'}</p>
                  </div>

                  <div className="rounded-xl border border-sky-200 bg-sky-50/40 p-4 space-y-1.5">
                    <p className="font-mono font-bold text-sky-900 uppercase">Found Report #{selected.found_item_full?.id}</p>
                    <p><strong>Item:</strong> {selected.found_item_full?.item_name}</p>
                    <p><strong>Category / Brand / Color:</strong> {selected.found_item_full?.category || '—'} / {selected.found_item_full?.brand || '—'} / {selected.found_item_full?.color || '—'}</p>
                    <p><strong>Location / Date:</strong> {selected.found_item_full?.location || '—'} ({selected.found_item_full?.event_date || '—'})</p>
                    <p><strong>Description:</strong> {selected.found_item_full?.description || '—'}</p>
                    <p className="pt-1 text-sky-950"><strong>Protected Details:</strong> {selected.found_item_full?.private_details || 'None'}</p>
                  </div>
                </div>

                {/* Matching Evidence */}
                <div className="rounded-xl border border-slate-200 p-4 space-y-2 text-xs">
                  <p className="font-semibold text-navy-900">Match Evidence &amp; Explanation</p>
                  <p className="text-slate-600">{selected.match.explanation}</p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
                    <div>
                      <p className="font-semibold text-emerald-800 mb-1">Supporting Signals</p>
                      <ul className="list-disc list-inside text-emerald-700 space-y-0.5">
                        {(selected.match.supporting_evidence || []).map((e, i) => <li key={i}>{e}</li>)}
                      </ul>
                    </div>
                    <div>
                      <p className="font-semibold text-rose-800 mb-1">Contradictions</p>
                      {selected.match.contradictory_evidence?.length ? (
                        <ul className="list-disc list-inside text-rose-700 space-y-0.5">
                          {selected.match.contradictory_evidence.map((e, i) => <li key={i}>{e}</li>)}
                        </ul>
                      ) : (
                        <p className="text-slate-500">None detected</p>
                      )}
                    </div>
                  </div>
                </div>

                {/* Verification Questions & Answers */}
                <div className="space-y-2.5">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Verification Questions &amp; Claimant Answers ({selected.questions?.length || 0})
                  </p>
                  {selected.questions?.length === 0 ? (
                    <p className="text-xs text-slate-500">No verification questions recorded yet.</p>
                  ) : (
                    selected.questions.map((q, idx) => (
                      <div key={q.id} className="rounded-xl border border-slate-200 p-3.5 text-xs space-y-1.5 bg-slate-50/50">
                        <p className="font-semibold text-navy-900">Q{idx + 1}: {q.question}</p>
                        <p className="text-slate-500">
                          Protected Expected Hint: <strong className="text-slate-800">{q.ground_truth_hint}</strong>
                        </p>
                        {q.attempts.map((a) => (
                          <div key={a.id} className="rounded-lg bg-white p-2.5 border border-slate-200">
                            <span className={a.is_correct ? 'text-emerald-700 font-bold' : 'text-rose-700 font-bold'}>
                              {a.is_correct ? '✔ PASS' : '✘ FAIL'}
                            </span>{' '}
                            — Claimant answered: &ldquo;{a.submitted_answer}&rdquo; ({a.grading_method}, conf={Math.round((a.ai_confidence || 0) * 100)}%)
                            <p className="text-slate-500 mt-0.5">{a.explanation}</p>
                          </div>
                        ))}
                      </div>
                    ))
                  )}
                </div>

                {/* Decision History or Action Controls */}
                {['connected', 'rejected'].includes(selected.match.status) ? (
                  <div className={`rounded-xl p-4 text-xs border ${
                    selected.match.status === 'connected'
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                      : 'bg-rose-50 border-rose-200 text-rose-900'
                  }`}>
                    <p className="font-bold uppercase">
                      {selected.match.status === 'connected' ? 'Handover Approved' : 'Handover Rejected'}
                    </p>
                    <p className="mt-1"><strong>Admin Note / Reason:</strong> {selected.match.admin_notes || 'N/A'}</p>
                    <p className="mt-0.5 font-mono text-[11px]">
                      Actioned by: {selected.reviewed_by_email || 'Admin'} at{' '}
                      {selected.reviewed_at ? new Date(selected.reviewed_at).toLocaleString() : 'N/A'}
                    </p>
                  </div>
                ) : (
                  <div className="space-y-4 pt-3 border-t border-slate-200">
                    {/* Approve */}
                    <div className="rounded-xl bg-emerald-50/70 border border-emerald-200 p-4 space-y-2.5">
                      <p className="text-xs font-bold text-emerald-900">1. Approve Handover &amp; Unlock Contact Details</p>
                      <div className="flex flex-wrap gap-2">
                        <input
                          value={approveNotes}
                          onChange={(e) => setApproveNotes(e.target.value)}
                          placeholder="Optional approval note…"
                          className="fm-input flex-1 text-xs"
                        />
                        <button
                          disabled={busy}
                          onClick={handleApprove}
                          className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-50"
                        >
                          Approve Handover
                        </button>
                      </div>
                    </div>

                    {/* Reject with reason */}
                    <form onSubmit={handleReject} className="rounded-xl bg-rose-50/70 border border-rose-200 p-4 space-y-2.5">
                      <p className="text-xs font-bold text-rose-900">2. Reject Handover (Reason Required)</p>
                      <div className="flex flex-wrap gap-2">
                        <input
                          required
                          value={rejectReason}
                          onChange={(e) => setRejectReason(e.target.value)}
                          placeholder="Enter explicit rejection reason…"
                          className="fm-input flex-1 text-xs"
                        />
                        <button
                          disabled={busy}
                          className="px-4 py-2 rounded-xl bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700 disabled:opacity-50"
                        >
                          Reject Claim
                        </button>
                      </div>
                    </form>

                    {/* Request Additional Verification */}
                    <form onSubmit={handleRequestMoreVerification} className="rounded-xl bg-indigo-50/70 border border-indigo-200 p-4 space-y-2.5">
                      <p className="text-xs font-bold text-indigo-900">3. Request Additional Verification</p>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        <input
                          required
                          value={extraQuestion}
                          onChange={(e) => setExtraQuestion(e.target.value)}
                          placeholder="Follow-up question for claimant…"
                          className="fm-input text-xs"
                        />
                        <input
                          required
                          value={extraExpected}
                          onChange={(e) => setExtraExpected(e.target.value)}
                          placeholder="Expected protected answer…"
                          className="fm-input text-xs"
                        />
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <input
                          value={extraNotes}
                          onChange={(e) => setExtraNotes(e.target.value)}
                          placeholder="Optional admin note…"
                          className="fm-input flex-1 text-xs"
                        />
                        <button
                          disabled={busy}
                          className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-50"
                        >
                          Send Extra Question
                        </button>
                      </div>
                    </form>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
