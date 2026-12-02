import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import client from '../api/client.js'
import StatusBadge from '../components/StatusBadge.jsx'

const AGENT_BADGES = {
  ReportUnderstandingAgent: 'bg-sky-50 text-sky-700 border-sky-200',
  InvestigationAgent: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  OwnershipVerificationAgent: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  NotificationFollowupAgent: 'bg-violet-50 text-violet-700 border-violet-200',
  CentralOrchestrator: 'bg-navy-900 text-white border-navy-900',
}

export default function AgentActivity({ adminMode = false }) {
  const [searchParams, setSearchParams] = useSearchParams()
  const initialInv = searchParams.get('investigationId') || ''

  const [investigations, setInvestigations] = useState([])
  const [selectedInvId, setSelectedInvId] = useState(initialInv)
  const [steps, setSteps] = useState([])
  const [agentFilter, setAgentFilter] = useState('')
  const [loading, setLoading] = useState(true)

  function loadData() {
    setLoading(true)
    const scope = adminMode ? 'all' : 'mine'
    Promise.all([
      client.get('/agents/investigations', { params: { scope } }),
      client.get('/agents/activity', {
        params: {
          scope,
          limit: 100,
          ...(agentFilter ? { agent_name: agentFilter } : {}),
          ...(selectedInvId ? { investigation_id: selectedInvId } : {}),
        },
      }),
    ])
      .then(([invRes, actRes]) => {
        setInvestigations(invRes.data)
        setSteps(actRes.data)
      })
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(loadData, [adminMode, agentFilter, selectedInvId])

  function selectInvestigation(id) {
    const val = id ? String(id) : ''
    setSelectedInvId(val)
    if (val) setSearchParams({ investigationId: val })
    else setSearchParams({})
  }

  const agents = [
    'ReportUnderstandingAgent',
    'InvestigationAgent',
    'OwnershipVerificationAgent',
    'NotificationFollowupAgent',
    'CentralOrchestrator',
  ]

  return (
    <div className="space-y-6 pb-12">
      <div className="fm-card-dark p-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="font-mono text-xs uppercase tracking-widest text-indigo-300">
            {adminMode ? 'Admin System Telemetry' : 'Persisted Execution Trace'}
          </p>
          <h1 className="font-display text-2xl font-bold mt-1">Agent Activity Monitor</h1>
          <p className="text-xs sm:text-sm text-slate-300 mt-1">
            Real backend events persisted in PostgreSQL/MySQL/SQLite: agent activation, dynamic tool selection,
            actual tool outputs, observations, replanning, and escalation.
          </p>
        </div>
        <button onClick={loadData} className="px-4 py-2 rounded-xl bg-white/10 text-xs font-semibold text-white hover:bg-white/20">
          Refresh Feed
        </button>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-2">
        <button
          onClick={() => setAgentFilter('')}
          className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${
            agentFilter === '' ? 'bg-navy-900 text-white border-navy-900' : 'bg-white border-slate-200 text-slate-600'
          }`}
        >
          All Agents
        </button>
        {agents.map((a) => (
          <button
            key={a}
            onClick={() => setAgentFilter(a)}
            className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${
              agentFilter === a ? 'bg-navy-900 text-white border-navy-900' : 'bg-white border-slate-200 text-slate-600'
            }`}
          >
            {a.replace('Agent', '')}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Investigations Sidebar */}
        <div className="space-y-2.5">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Investigations ({investigations.length})
            </h2>
            {selectedInvId && (
              <button onClick={() => selectInvestigation('')} className="text-xs font-semibold text-brand-600">
                Show All
              </button>
            )}
          </div>

          {investigations.length === 0 ? (
            <div className="fm-card p-5 text-xs text-slate-500">No investigations recorded yet.</div>
          ) : (
            investigations.map((inv) => (
              <button
                key={inv.id}
                onClick={() => selectInvestigation(inv.id)}
                className={`w-full text-left fm-card p-4 space-y-1.5 transition ${
                  String(selectedInvId) === String(inv.id)
                    ? 'border-brand-500 ring-2 ring-brand-500/15'
                    : 'hover:border-slate-300'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-bold text-navy-900">Investigation #{inv.id}</span>
                  <StatusBadge status={inv.status} />
                </div>
                <p className="text-xs text-slate-600 line-clamp-2">{inv.goal}</p>
                <div className="flex flex-wrap gap-1 pt-1">
                  <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">
                    Stage: {inv.current_stage}
                  </span>
                  <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700">
                    {inv.iteration_count} iter(s) · {inv.tools_used?.length || 0} tools
                  </span>
                </div>
              </button>
            ))
          )}
        </div>

        {/* Live Steps Timeline */}
        <div className="lg:col-span-2 space-y-3">
          {loading ? (
            <div className="fm-card p-6 text-sm text-slate-500">Loading execution trace…</div>
          ) : steps.length === 0 ? (
            <div className="fm-card p-8 text-sm text-slate-500">
              No agent events found for the current filter. Submit a lost or found report to observe live reasoning.
            </div>
          ) : (
            steps.map((s) => (
              <div
                key={s.id}
                className={`fm-card p-5 space-y-2.5 ${
                  s.replan_note ? 'border-amber-400 bg-amber-50/30' : ''
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`text-xs font-semibold px-2.5 py-0.5 rounded-full border ${AGENT_BADGES[s.agent_name] || 'bg-slate-100 text-slate-700'}`}>
                      {s.agent_name}
                    </span>
                    <span className="font-mono text-[11px] font-semibold px-2 py-0.5 rounded bg-navy-900 text-white">
                      {s.stage}
                    </span>
                    {s.selected_tool && (
                      <span className="font-mono text-[11px] font-semibold px-2 py-0.5 rounded bg-brand-50 text-brand-700 border border-brand-200">
                        Tool: {s.selected_tool}
                      </span>
                    )}
                    {s.investigation_id && (
                      <span className="font-mono text-[11px] text-slate-400">Inv #{s.investigation_id}</span>
                    )}
                  </div>
                  <div className="text-[11px] text-slate-400 font-mono">
                    {s.duration_ms != null ? `${s.duration_ms}ms · ` : ''}
                    {s.created_at ? new Date(s.created_at).toLocaleString() : ''}
                  </div>
                </div>

                <div>
                  <p className="text-sm font-bold text-navy-900 capitalize">
                    {s.decision.replaceAll('_', ' ')}
                    {s.confidence != null && (
                      <span className="font-mono text-xs font-normal text-slate-500 ml-2">
                        (score/conf: {Math.round(s.confidence * 100)}%)
                      </span>
                    )}
                  </p>
                  {s.reason_for_selection && (
                    <p className="text-xs text-brand-700 mt-1">
                      <strong>Why tool selected:</strong> {s.reason_for_selection}
                    </p>
                  )}
                  {s.reasoning && s.reasoning !== s.reason_for_selection && (
                    <p className="text-xs text-slate-600 mt-1">{s.reasoning}</p>
                  )}
                </div>

                {s.observation && (
                  <div className="rounded-xl bg-slate-50 border border-slate-200/80 px-3 py-2 text-xs text-slate-700">
                    <strong className="text-navy-900">Observation:</strong> {s.observation}
                  </div>
                )}

                {s.replan_note && (
                  <div className="rounded-xl bg-amber-100/70 border border-amber-300 px-3 py-2 text-xs text-amber-950 font-medium">
                    <strong>Replanning triggered:</strong> {s.replan_note}
                  </div>
                )}

                {s.tool_output && Object.keys(s.tool_output).length > 0 && (
                  <details className="text-xs">
                    <summary className="cursor-pointer font-mono text-slate-500 hover:text-navy-900">
                      Inspect raw tool output JSON
                    </summary>
                    <pre className="mt-2 rounded-xl bg-navy-950 text-slate-200 p-3 overflow-x-auto font-mono text-[11px]">
                      {JSON.stringify(s.tool_output, null, 2)}
                    </pre>
                  </details>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  )
}
