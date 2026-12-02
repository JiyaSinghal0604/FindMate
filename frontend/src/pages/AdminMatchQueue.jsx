import { useEffect, useState } from 'react'
import client from '../api/client.js'
import MatchCard from '../components/MatchCard.jsx'

export default function AdminMatchQueue() {
  const [matches, setMatches] = useState([])
  const [statusFilter, setStatusFilter] = useState('')
  const [loading, setLoading] = useState(true)

  function load() {
    setLoading(true)
    client
      .get('/admin/matches', { params: statusFilter ? { status: statusFilter } : {} })
      .then((r) => setMatches(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(load, [statusFilter])

  async function escalate(matchId) {
    const notes = window.prompt('Escalation reason:', 'Needs manual verification review')
    if (notes === null) return
    await client.post(`/admin/matches/${matchId}/escalate`, { notes })
    load()
  }

  return (
    <div className="space-y-6 pb-12">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-navy-900">Match Investigation Queue</h1>
          <p className="text-sm text-slate-500">Inspect all candidate pairs, signal breakdowns, and evidence conflicts.</p>
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="fm-input w-56"
        >
          <option value="">All Statuses</option>
          <option value="pending">Pending</option>
          <option value="verifying">Verifying</option>
          <option value="awaiting_admin_approval">Awaiting Admin Approval</option>
          <option value="escalated">Escalated</option>
          <option value="connected">Connected</option>
          <option value="rejected">Rejected</option>
        </select>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading match queue…</p>
      ) : matches.length === 0 ? (
        <div className="fm-card p-8 text-sm text-slate-500">No matches in this filter.</div>
      ) : (
        <div className="space-y-4">
          {matches.map((m) => (
            <div key={m.id} className="space-y-2">
              <MatchCard match={m} showAction={false} />
              <div className="flex justify-end gap-2">
                {m.status !== 'escalated' && m.status !== 'connected' && (
                  <button onClick={() => escalate(m.id)} className="fm-btn-secondary text-xs py-1.5">
                    Escalate Match
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
