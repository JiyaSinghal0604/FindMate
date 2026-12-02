import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import client from '../api/client.js'
import StatusBadge from '../components/StatusBadge.jsx'

export default function Verification() {
  const { matchId } = useParams()
  const [matches, setMatches] = useState([])
  const [selected, setSelected] = useState(null)
  const [questions, setQuestions] = useState([])
  const [answers, setAnswers] = useState({})
  const [feedback, setFeedback] = useState({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  function loadMatches() {
    client
      .get('/matches')
      .then((r) => {
        setMatches(r.data)
        if (matchId) {
          const found = r.data.find((m) => String(m.id) === String(matchId))
          if (found) selectMatch(found)
        } else if (r.data.length > 0 && !selected) {
          selectMatch(r.data[0])
        }
      })
      .catch(() => {})
  }

  useEffect(loadMatches, [matchId])

  async function selectMatch(match) {
    setSelected(match)
    setError('')
    setFeedback({})
    try {
      const res = await client.get(`/matches/${match.id}/verification/questions`)
      setQuestions(res.data.questions || [])
    } catch {
      setQuestions([])
    }
  }

  async function startVerification() {
    if (!selected) return
    setBusy(true)
    setError('')
    try {
      const res = await client.post(`/matches/${selected.id}/verification/start`)
      setQuestions(res.data.questions || [])
      loadMatches()
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not start verification.')
    } finally {
      setBusy(false)
    }
  }

  async function submitAnswer(qid) {
    if (!selected || !answers[qid]?.trim()) return
    setBusy(true)
    setError('')
    try {
      const res = await client.post(`/matches/${selected.id}/verification/answer`, {
        question_id: qid,
        answer: answers[qid],
      })
      setFeedback((f) => ({ ...f, [qid]: res.data }))
      const qRes = await client.get(`/matches/${selected.id}/verification/questions`)
      setQuestions(qRes.data.questions || [])
      loadMatches()
    } catch (err) {
      setError(err.response?.data?.detail || 'Answer submission failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6 pb-12">
      <div>
        <h1 className="font-display text-2xl font-bold text-navy-900">Ownership Verification</h1>
        <p className="text-sm text-slate-500">
          Answer private challenge questions generated from protected finder details. Passed claims advance to Admin Handover Approval.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="space-y-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Your Matches</h2>
          {matches.length === 0 && (
            <div className="fm-card p-5 text-sm text-slate-500">No matches available for verification.</div>
          )}
          {matches.map((m) => (
            <button
              key={m.id}
              onClick={() => selectMatch(m)}
              className={`w-full text-left fm-card p-4 transition ${
                selected?.id === m.id ? 'border-brand-500 ring-2 ring-brand-500/15' : 'hover:border-slate-300'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs text-slate-500">Match #{m.id}</span>
                <StatusBadge status={m.status} />
              </div>
              <p className="font-display font-bold text-sm text-navy-900 mt-1 truncate">
                {m.lost_item?.item_name} ↔ {m.found_item?.item_name}
              </p>
              <p className="text-xs text-slate-500 mt-0.5">
                {Math.round(m.confidence_score * 100)}% index · {m.is_claimant ? 'You are claimant' : 'You are finder'}
              </p>
            </button>
          ))}
        </div>

        <div className="lg:col-span-2">
          {!selected ? (
            <div className="fm-card p-8 text-sm text-slate-500">Select a match to view verification status.</div>
          ) : (
            <div className="fm-card p-6 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-100">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="font-display text-lg font-bold text-navy-900">
                      Match #{selected.id}: {selected.lost_item?.item_name}
                    </h2>
                    <StatusBadge status={selected.status} />
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    {selected.is_claimant
                      ? 'Prove ownership by answering private questions without revealing them to others.'
                      : 'You reported the found item. The claimant must pass these checks before contact unlock.'}
                  </p>
                </div>
                {selected.is_claimant && questions.length === 0 && !['rejected', 'connected'].includes(selected.status) && (
                  <button onClick={startVerification} disabled={busy} className="fm-btn-primary text-xs">
                    {busy ? 'Generating…' : 'Start Ownership Verification'}
                  </button>
                )}
              </div>

              {selected.status === 'awaiting_admin_approval' && (
                <div className="rounded-xl bg-purple-50 border border-purple-200 p-4 text-sm text-purple-900">
                  <strong>Verification Passed!</strong> Your claim is now in the Administrator Handover Approval queue.
                  Once approved, contact details will unlock automatically.
                </div>
              )}

              {selected.status === 'escalated' && (
                <div className="rounded-xl bg-orange-50 border border-orange-200 p-4 text-sm text-orange-900">
                  <strong>Case Escalated:</strong> Ambiguous or repeated verification attempts flagged for human administrator review.
                </div>
              )}

              {selected.status === 'rejected' && (
                <div className="rounded-xl bg-rose-50 border border-rose-200 p-4 text-sm text-rose-900">
                  <strong>Verification Rejected:</strong> Answers did not match the finder&apos;s protected details.
                </div>
              )}

              {selected.counterparty_contact && (
                <div className="rounded-xl bg-emerald-900 text-white p-4">
                  <p className="text-xs uppercase tracking-wider text-emerald-300 font-semibold">Handover Approved</p>
                  <p className="font-semibold text-sm mt-1">
                    Contact: {selected.counterparty_contact.full_name} ({selected.counterparty_contact.email}
                    {selected.counterparty_contact.phone ? `, ${selected.counterparty_contact.phone}` : ''})
                  </p>
                </div>
              )}

              {error && (
                <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-700">{error}</div>
              )}

              <div className="space-y-4">
                {questions.map((q, idx) => {
                  const fb = feedback[q.question_id]
                  const isCorrect = fb ? fb.correct : q.latest_is_correct
                  const exp = fb ? fb.explanation : q.latest_explanation
                  return (
                    <div key={q.question_id} className="rounded-xl border border-slate-200 p-4 space-y-3 bg-slate-50/50">
                      <p className="text-sm font-semibold text-navy-900">
                        Q{idx + 1}. {q.question}
                      </p>

                      {selected.is_claimant && !['connected', 'rejected', 'awaiting_admin_approval'].includes(selected.status) && (
                        <div className="flex gap-2">
                          <input
                            value={answers[q.question_id] || ''}
                            onChange={(e) => setAnswers({ ...answers, [q.question_id]: e.target.value })}
                            placeholder="Type your specific answer…"
                            className="fm-input flex-1 text-sm"
                          />
                          <button
                            onClick={() => submitAnswer(q.question_id)}
                            disabled={busy}
                            className="fm-btn-primary text-xs px-4"
                          >
                            Submit
                          </button>
                        </div>
                      )}

                      {exp && (
                        <p className={`text-xs font-medium ${isCorrect ? 'text-emerald-700' : 'text-rose-700'}`}>
                          {isCorrect ? '✔ Verified: ' : '✘ Review: '}
                          {exp}
                        </p>
                      )}
                    </div>
                  )
                })}
              </div>

              <div className="pt-2 flex justify-end">
                <Link to="/agents" className="text-xs font-semibold text-brand-600 hover:text-brand-700">
                  Inspect Verification Decisions in Agent Monitor →
                </Link>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
