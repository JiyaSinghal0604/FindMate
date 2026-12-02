import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import client from '../api/client.js'
import ItemCard from '../components/ItemCard.jsx'
import MatchCard from '../components/MatchCard.jsx'
import { useAuth } from '../context/AuthContext.jsx'

export default function Dashboard() {
  const { user } = useAuth()
  const [summary, setSummary] = useState(null)
  const [chatMsg, setChatMsg] = useState('')
  const [chatRes, setChatRes] = useState(null)
  const [chatBusy, setChatBusy] = useState(false)

  function load() {
    client.get('/dashboard/summary').then((r) => setSummary(r.data)).catch(() => {})
  }

  useEffect(load, [])

  async function runQuickSearch(e) {
    e.preventDefault()
    if (!chatMsg.trim()) return
    setChatBusy(true)
    try {
      const r = await client.post('/chat', { message: chatMsg })
      setChatRes(r.data)
    } catch {
      setChatRes({ reply: 'Search unavailable right now.', matches: [] })
    } finally {
      setChatBusy(false)
    }
  }

  const counts = summary?.counts || {
    lost: 0,
    found: 0,
    matches: 0,
    investigations: 0,
    unread_notifications: 0,
    clarifications_needed: 0,
  }

  return (
    <div className="space-y-8 pb-12">
      <div className="fm-card-dark p-6 sm:p-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="font-mono text-xs uppercase tracking-wider text-indigo-300">Investigation Workspace</p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold mt-1">
            Welcome back, {user?.full_name}
          </h1>
          <p className="text-sm text-slate-300 mt-1">
            Track your lost &amp; found reports, inspect live agent traces, and complete ownership verification.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Link to="/report-lost" className="fm-btn-primary text-xs py-2.5 px-4">Report Lost</Link>
          <Link to="/report-found" className="px-4 py-2.5 rounded-xl bg-white text-navy-900 text-xs font-semibold hover:bg-slate-100">
            Report Found
          </Link>
        </div>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3.5">
        {[
          ['Lost Reports', counts.lost, '/my-lost', 'text-navy-900'],
          ['Found Reports', counts.found, '/my-found', 'text-navy-900'],
          ['Possible Matches', counts.matches, '/matches', 'text-brand-600'],
          ['Investigations', counts.investigations, '/agents', 'text-violet-600'],
          ['Unread Alerts', counts.unread_notifications, '/notifications', 'text-amber-600'],
          ['Needs Clarification', counts.clarifications_needed, '/my-lost', 'text-rose-600'],
        ].map(([label, val, to, color]) => (
          <Link key={label} to={to} className="fm-card p-4 hover:border-brand-500/40 transition">
            <p className={`font-mono text-2xl font-bold ${color}`}>{val}</p>
            <p className="text-xs text-slate-500 mt-1 font-medium">{label}</p>
          </Link>
        ))}
      </div>

      {/* Quick Semantic Search Bar */}
      <div className="fm-card p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-display font-bold text-sm text-navy-900">Quick Semantic Pool Query</h2>
          <Link to="/agents" className="text-xs font-semibold text-brand-600 hover:text-brand-700">
            Open Agent Activity Monitor →
          </Link>
        </div>
        <form onSubmit={runQuickSearch} className="flex gap-2">
          <input
            value={chatMsg}
            onChange={(e) => setChatMsg(e.target.value)}
            placeholder="Describe an item to search open found reports (e.g. 'blue bottle near library')…"
            className="fm-input flex-1"
          />
          <button disabled={chatBusy} className="fm-btn-dark px-5">
            {chatBusy ? 'Searching…' : 'Search Pool'}
          </button>
        </form>
        {chatRes && (
          <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-sm text-slate-700 whitespace-pre-line">
            {chatRes.reply}
          </div>
        )}
      </div>

      {/* Top Matches */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-lg font-bold text-navy-900">Top Candidate Matches</h2>
          <Link to="/matches" className="text-xs font-semibold text-brand-600">View all →</Link>
        </div>
        {(!summary || summary.top_matches.length === 0) ? (
          <div className="fm-card p-6 text-sm text-slate-500">
            No matches yet. Submit a lost or found report to launch an autonomous investigation.
          </div>
        ) : (
          <div className="space-y-4">
            {summary.top_matches.map((m) => <MatchCard key={m.id} match={m} />)}
          </div>
        )}
      </section>

      {/* Recent Lost & Found */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-bold text-navy-900">Recent Lost Reports</h2>
            <Link to="/my-lost" className="text-xs font-semibold text-brand-600">Manage all →</Link>
          </div>
          {summary?.recent_lost?.length ? (
            summary.recent_lost.map((i) => <ItemCard key={i.id} item={i} onUpdated={load} />)
          ) : (
            <div className="fm-card p-5 text-sm text-slate-500">No lost reports yet.</div>
          )}
        </section>

        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-bold text-navy-900">Recent Found Reports</h2>
            <Link to="/my-found" className="text-xs font-semibold text-brand-600">Manage all →</Link>
          </div>
          {summary?.recent_found?.length ? (
            summary.recent_found.map((i) => <ItemCard key={i.id} item={i} onUpdated={load} />)
          ) : (
            <div className="fm-card p-5 text-sm text-slate-500">No found reports yet.</div>
          )}
        </section>
      </div>
    </div>
  )
}
