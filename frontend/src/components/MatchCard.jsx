import { Link } from 'react-router-dom'
import StatusBadge from './StatusBadge.jsx'

const SIGNAL_LABELS = [
  ['text', 'Text Semantic'],
  ['image', 'Visual Similarity'],
  ['category', 'Category'],
  ['color', 'Color'],
  ['brand', 'Brand'],
  ['location', 'Location'],
  ['time', 'Time Proximity'],
]

export default function MatchCard({ match, showAction = true }) {
  const indexPct = Math.round((match.confidence_score || 0) * 100)
  const signals = match.signal_scores || {}

  return (
    <div className="fm-card p-5 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1 min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="font-mono text-xs px-2 py-0.5 rounded bg-navy-900 text-white">
              Match #{match.id}
            </span>
            <StatusBadge status={match.status} />
            <span className="text-xs text-slate-500">
              Hybrid Compatibility Index: <strong className="text-navy-900 font-mono">{indexPct}/100</strong>
            </span>
          </div>
          <h3 className="font-display font-bold text-lg text-navy-900">
            {match.lost_item?.item_name || `Lost #${match.lost_item_id}`}
            <span className="mx-2 text-slate-400">↔</span>
            {match.found_item?.item_name || `Found #${match.found_item_id}`}
          </h3>
          {match.explanation && (
            <p className="text-xs text-slate-500">{match.explanation}</p>
          )}
        </div>

        <div className="flex items-center gap-3">
          <div className="text-right">
            <div className="font-mono text-xl font-bold text-brand-600">{indexPct}%</div>
            <div className="text-[10px] uppercase tracking-wider text-slate-400">Similarity Index</div>
          </div>
          {showAction && (
            <Link to={`/verification/${match.id}`} className="fm-btn-primary text-xs py-2 px-3.5">
              {match.status === 'connected'
                ? 'View Handover'
                : match.is_claimant
                ? 'Verify Ownership'
                : 'Inspect Match'}
            </Link>
          )}
        </div>
      </div>

      {/* Signal Breakdown */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2">
        {SIGNAL_LABELS.map(([key, label]) => {
          const val = signals[key]
          const available = val !== null && val !== undefined
          const pct = available ? Math.round(val * 100) : 0
          return (
            <div key={key} className="rounded-xl bg-slate-50 border border-slate-200/70 p-2.5">
              <div className="text-[10px] font-medium text-slate-500 truncate">{label}</div>
              <div className="font-mono text-xs font-bold text-navy-900 mt-0.5">
                {available ? `${pct}%` : 'N/A'}
              </div>
              <div className="h-1.5 rounded-full bg-slate-200 mt-1 overflow-hidden">
                <div
                  className={`h-full rounded-full ${
                    !available ? 'bg-slate-300' : pct >= 70 ? 'bg-emerald-500' : pct >= 45 ? 'bg-brand-500' : 'bg-rose-400'
                  }`}
                  style={{ width: `${available ? pct : 0}%` }}
                />
              </div>
            </div>
          )
        })}
      </div>

      {/* Evidence, Contradictions & Missing Info */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
        <div className="rounded-xl bg-emerald-50/70 border border-emerald-200/70 p-3">
          <p className="font-semibold text-emerald-900 mb-1">Supporting Evidence</p>
          {match.supporting_evidence?.length ? (
            <ul className="space-y-1 text-emerald-800 list-disc list-inside">
              {match.supporting_evidence.map((e, i) => <li key={i}>{e}</li>)}
            </ul>
          ) : (
            <p className="text-emerald-700/70">None recorded</p>
          )}
        </div>

        <div className="rounded-xl bg-rose-50/70 border border-rose-200/70 p-3">
          <p className="font-semibold text-rose-900 mb-1">Contradictory Evidence</p>
          {match.contradictory_evidence?.length ? (
            <ul className="space-y-1 text-rose-800 list-disc list-inside">
              {match.contradictory_evidence.map((e, i) => <li key={i}>{e}</li>)}
            </ul>
          ) : (
            <p className="text-rose-700/70">No contradictions detected</p>
          )}
        </div>

        <div className="rounded-xl bg-slate-50 border border-slate-200/70 p-3">
          <p className="font-semibold text-slate-800 mb-1">Missing Information</p>
          {match.missing_information?.length ? (
            <ul className="space-y-1 text-slate-600 list-disc list-inside">
              {match.missing_information.map((e, i) => <li key={i}>{e}</li>)}
            </ul>
          ) : (
            <p className="text-slate-500">All primary signals available</p>
          )}
        </div>
      </div>

      {match.counterparty_contact && (
        <div className="rounded-xl bg-emerald-900 text-white p-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs uppercase tracking-wider text-emerald-300 font-semibold">
              Handover Approved — Contact Unlocked
            </p>
            <p className="font-display font-semibold text-sm mt-0.5">
              {match.counterparty_contact.full_name} · {match.counterparty_contact.email}
              {match.counterparty_contact.phone ? ` · ${match.counterparty_contact.phone}` : ''}
            </p>
          </div>
          <span className="text-xs bg-white/15 px-3 py-1 rounded-full">Ready to Reunite</span>
        </div>
      )}
    </div>
  )
}
