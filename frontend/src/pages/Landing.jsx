import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import client from '../api/client.js'
import { useAuth } from '../context/AuthContext.jsx'

export default function Landing() {
  const { user } = useAuth()
  const [stats, setStats] = useState({
    total_reports: 0,
    investigations_run: 0,
    reunited_items: 0,
    autonomous_agents: 4,
  })

  useEffect(() => {
    client.get('/public/stats').then((r) => setStats(r.data)).catch(() => {})
  }, [])

  return (
    <div className="space-y-16 pb-12">
      {/* Hero */}
      <section className="rounded-3xl bg-gradient-to-br from-navy-950 via-navy-900 to-navy-800 text-white p-8 sm:p-12 lg:p-16 border border-white/10 shadow-xl relative overflow-hidden">
        <div className="absolute -top-24 -right-24 w-80 h-80 rounded-full bg-brand-500/20 blur-3xl pointer-events-none" />
        <div className="absolute -bottom-24 -left-24 w-80 h-80 rounded-full bg-violet-500/20 blur-3xl pointer-events-none" />

        <div className="relative max-w-3xl space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-white/15 text-xs font-medium text-brand-100">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse-soft" />
            Autonomous Multi-Agent Investigation System
          </div>

          <h1 className="font-display text-3xl sm:text-5xl font-extrabold tracking-tight leading-tight">
            FindMate
            <span className="block text-transparent bg-clip-text bg-gradient-to-r from-brand-100 via-indigo-300 to-violet-300 mt-1">
              Investigating lost belongings with autonomous AI.
            </span>
          </h1>

          <p className="text-slate-300 text-base sm:text-lg leading-relaxed max-w-2xl">
            &ldquo;An AI agent that investigates lost belongings and helps reunite them with their owners.&rdquo;
            Unlike static keyword boards, FindMate plans investigations, dynamically selects text, visual,
            spatial, and metadata tools, replans around ambiguity, and verifies ownership privately before
            human handover approval.
          </p>

          <div className="flex flex-wrap gap-3 pt-2">
            <Link to="/report-lost" className="fm-btn-primary px-5 py-3">
              Report Lost Item
            </Link>
            <Link
              to="/report-found"
              className="inline-flex items-center justify-center rounded-xl bg-white text-navy-900 px-5 py-3 text-sm font-semibold hover:bg-slate-100 transition"
            >
              Report Found Item
            </Link>
            <Link
              to={user ? (user.role === 'admin' ? '/admin' : '/dashboard') : '/how-it-works'}
              className="inline-flex items-center justify-center rounded-xl border border-white/20 bg-white/5 px-5 py-3 text-sm font-medium text-white hover:bg-white/10 transition"
            >
              {user ? 'Open Workspace' : 'How FindMate Works'}
            </Link>
          </div>
        </div>

        {/* Live KPI Strip */}
        <div className="relative grid grid-cols-2 sm:grid-cols-4 gap-4 mt-12 pt-8 border-t border-white/10">
          <div>
            <p className="font-mono text-2xl sm:text-3xl font-bold text-white">{stats.autonomous_agents}</p>
            <p className="text-xs text-slate-400 mt-0.5">Specialized AI Agents</p>
          </div>
          <div>
            <p className="font-mono text-2xl sm:text-3xl font-bold text-white">{stats.total_reports}</p>
            <p className="text-xs text-slate-400 mt-0.5">Active & Resolved Reports</p>
          </div>
          <div>
            <p className="font-mono text-2xl sm:text-3xl font-bold text-indigo-300">{stats.investigations_run}</p>
            <p className="text-xs text-slate-400 mt-0.5">Autonomous Investigations</p>
          </div>
          <div>
            <p className="font-mono text-2xl sm:text-3xl font-bold text-emerald-300">{stats.reunited_items}</p>
            <p className="text-xs text-slate-400 mt-0.5">Verified Handovers</p>
          </div>
        </div>
      </section>

      {/* 4 Agents Overview */}
      <section className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-brand-600">Multi-Agent Core</p>
            <h2 className="font-display text-2xl sm:text-3xl font-bold text-navy-900 mt-1">
              Four cooperating agents behind every case
            </h2>
          </div>
          <Link to="/how-it-works" className="text-sm font-semibold text-brand-600 hover:text-brand-700">
            Explore full architecture →
          </Link>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
          {[
            {
              tag: 'Agent 01',
              title: 'Report Understanding Agent',
              desc: 'Extracts structured item attributes, scores completeness, flags contradictions, and asks clarifying prompts.',
            },
            {
              tag: 'Agent 02',
              title: 'Investigation Agent',
              desc: 'Plans searches, dynamically selects text, CLIP visual, metadata, location & time tools, and replans on ties.',
            },
            {
              tag: 'Agent 03',
              title: 'Ownership Verification Agent',
              desc: 'Generates non-leading challenge questions from hidden finder details and grades claims without trusting LLM scores blindly.',
            },
            {
              tag: 'Agent 04',
              title: 'Notification & Follow-up Agent',
              desc: 'Sends deduplicated match alerts, tracks pending verifications, and routes passed claims to admin handover approval.',
            },
          ].map((a) => (
            <div key={a.tag} className="fm-card p-6 flex flex-col justify-between space-y-3 hover:border-brand-500/40 transition">
              <div>
                <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-brand-600 bg-brand-50 px-2.5 py-1 rounded-full">
                  {a.tag}
                </span>
                <h3 className="font-display font-bold text-navy-900 text-lg mt-3">{a.title}</h3>
                <p className="text-sm text-slate-600 mt-2 leading-relaxed">{a.desc}</p>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
