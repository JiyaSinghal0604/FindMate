import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import client from '../api/client.js'
import StatusBadge from '../components/StatusBadge.jsx'

export default function AdminDashboard() {
  const [stats, setStats] = useState(null)
  const [pendingHandovers, setPendingHandovers] = useState([])

  useEffect(() => {
    client.get('/admin/overview').then((r) => setStats(r.data)).catch(() => {})
    client.get('/admin/handovers').then((r) => setPendingHandovers(r.data.pending || [])).catch(() => {})
  }, [])

  const cards = stats
    ? [
        ['Registered Users', stats.users, '/admin/audit', 'text-navy-900'],
        ['Lost Reports', stats.lost_reports, '/admin/reports', 'text-navy-900'],
        ['Found Reports', stats.found_reports, '/admin/reports', 'text-navy-900'],
        ['Pending Handover Approvals', stats.awaiting_admin_approval, '/admin/handovers', 'text-purple-600'],
        ['Escalated Cases', stats.escalated_matches, '/admin/handovers', 'text-orange-600'],
        ['Suspicious Reports', stats.suspicious_reports, '/admin/reports', 'text-rose-600'],
        ['Approved Handovers', stats.connected_handovers, '/admin/handovers', 'text-emerald-600'],
        ['Agent Decisions Logged', stats.agent_decisions_total, '/admin/agents', 'text-brand-600'],
      ]
    : []

  return (
    <div className="space-y-8 pb-12">
      <div className="fm-card-dark p-6 sm:p-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="font-mono text-xs uppercase tracking-widest text-violet-300">Administrator Console</p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold mt-1">FindMate Operations Hub</h1>
          <p className="text-sm text-slate-300 mt-1">
            Review verified claims awaiting handover approval, inspect autonomous agent investigations, and manage audit trails.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/admin/handovers" className="fm-btn-primary text-xs">
            Pending Handovers ({pendingHandovers.length})
          </Link>
          <Link to="/admin/agents" className="px-4 py-2.5 rounded-xl bg-white/10 text-xs font-semibold hover:bg-white/20">
            Live Agent Monitor
          </Link>
        </div>
      </div>

      {!stats ? (
        <p className="text-sm text-slate-500">Loading admin metrics…</p>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {cards.map(([label, val, to, color]) => (
            <Link key={label} to={to} className="fm-card p-5 hover:border-brand-500/40 transition">
              <p className={`font-mono text-3xl font-bold ${color}`}>{val}</p>
              <p className="text-xs text-slate-500 font-medium mt-1">{label}</p>
            </Link>
          ))}
        </div>
      )}

      {/* Pending Handover Approvals Preview */}
      <section className="fm-card p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-lg font-bold text-navy-900">Pending Handover Approvals</h2>
            <p className="text-xs text-slate-500">
              Claims that passed ownership verification or require administrator review before contact unlock.
            </p>
          </div>
          <Link to="/admin/handovers" className="text-xs font-semibold text-brand-600 hover:text-brand-700">
            Open Full Review Queue →
          </Link>
        </div>

        {pendingHandovers.length === 0 ? (
          <div className="rounded-xl bg-slate-50 border border-slate-200 p-5 text-sm text-slate-500">
            No claims are currently awaiting administrator handover approval.
          </div>
        ) : (
          <div className="space-y-2.5">
            {pendingHandovers.map((entry) => (
              <div
                key={entry.match.id}
                className="rounded-xl border border-slate-200 p-4 flex flex-wrap items-center justify-between gap-3 hover:border-brand-500/40 transition"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-navy-900">Claim #{entry.match.id}</span>
                    <StatusBadge status={entry.match.status} />
                    <span className="font-mono text-xs text-brand-700">
                      {Math.round(entry.match.confidence_score * 100)}% index
                    </span>
                  </div>
                  <p className="text-sm font-semibold text-navy-900">
                    {entry.lost_item_full?.item_name} ↔ {entry.found_item_full?.item_name}
                  </p>
                  <p className="text-xs text-slate-500">
                    Claimant: <strong>{entry.claimant?.full_name}</strong> ({entry.claimant?.email}) · Submitted{' '}
                    {entry.match.created_at ? new Date(entry.match.created_at).toLocaleString() : 'recently'}
                  </p>
                </div>
                <Link to={`/admin/handovers?claimId=${entry.match.id}`} className="fm-btn-primary text-xs py-2 px-4">
                  Review Claim
                </Link>
              </div>
            ))}
          </div>
        )}
      </section>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {[
          ['Report Management', 'Inspect all lost & found reports, private details, and flag suspicious submissions.', '/admin/reports'],
          ['Match Investigation Queue', 'Review hybrid match scores, supporting vs contradictory evidence, and escalations.', '/admin/matches'],
          ['Audit Logs', 'Inspect complete immutable history of approvals, rejections, and verifications.', '/admin/audit'],
        ].map(([title, desc, to]) => (
          <Link key={to} to={to} className="fm-card p-6 hover:border-brand-500/40 transition space-y-2">
            <h2 className="font-display font-bold text-navy-900">{title} →</h2>
            <p className="text-xs text-slate-600 leading-relaxed">{desc}</p>
          </Link>
        ))}
      </div>
    </div>
  )
}
