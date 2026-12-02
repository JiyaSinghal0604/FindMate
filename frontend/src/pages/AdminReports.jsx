import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import client from '../api/client.js'
import StatusBadge from '../components/StatusBadge.jsx'

export default function AdminReports() {
  const [reports, setReports] = useState([])
  const [typeFilter, setTypeFilter] = useState('all')
  const [suspiciousOnly, setSuspiciousOnly] = useState(false)
  const [loading, setLoading] = useState(true)

  function load() {
    setLoading(true)
    client
      .get('/admin/reports', {
        params: {
          report_type: typeFilter,
          suspicious_only: suspiciousOnly,
        },
      })
      .then((r) => setReports(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(load, [typeFilter, suspiciousOnly])

  async function toggleFlag(report) {
    const next = !report.is_suspicious
    const reason = next ? window.prompt('Reason for flagging as suspicious:', 'Inconsistent or duplicate claim') : null
    if (next && reason === null) return
    await client.post(`/admin/reports/${report.report_type}/${report.id}/flag`, {
      is_suspicious: next,
      reason,
    })
    load()
  }

  return (
    <div className="space-y-6 pb-12">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-navy-900">Report Management</h1>
          <p className="text-sm text-slate-500">All lost &amp; found submissions including protected details for admin inspection.</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {['all', 'lost', 'found'].map((t) => (
            <button
              key={t}
              onClick={() => setTypeFilter(t)}
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold border capitalize ${
                typeFilter === t ? 'bg-navy-900 text-white border-navy-900' : 'bg-white border-slate-200 text-slate-600'
              }`}
            >
              {t}
            </button>
          ))}
          <button
            onClick={() => setSuspiciousOnly((v) => !v)}
            className={`px-3 py-1.5 rounded-xl text-xs font-semibold border ${
              suspiciousOnly ? 'bg-rose-600 text-white border-rose-600' : 'bg-white border-slate-200 text-slate-600'
            }`}
          >
            Suspicious Only
          </button>
        </div>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading reports…</p>
      ) : reports.length === 0 ? (
        <div className="fm-card p-8 text-sm text-slate-500">No reports match the current filter.</div>
      ) : (
        <div className="space-y-3">
          {reports.map((r) => (
            <div key={`${r.report_type}-${r.id}`} className="fm-card p-5 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`font-mono text-[11px] uppercase px-2 py-0.5 rounded font-bold ${
                    r.report_type === 'lost' ? 'bg-amber-100 text-amber-900' : 'bg-sky-100 text-sky-900'
                  }`}>
                    {r.report_type} #{r.id}
                  </span>
                  <h3 className="font-display font-bold text-navy-900">{r.item_name}</h3>
                  <StatusBadge status={r.status} />
                  {r.is_suspicious && (
                    <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-rose-100 text-rose-800">
                      Suspicious: {r.suspicious_reason}
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  {r.investigation_id && (
                    <Link to={`/admin/agents?investigationId=${r.investigation_id}`} className="fm-btn-secondary text-xs py-1.5 px-3">
                      Trace #{r.investigation_id}
                    </Link>
                  )}
                  <button
                    onClick={() => toggleFlag(r)}
                    className={`px-3 py-1.5 rounded-xl text-xs font-semibold border ${
                      r.is_suspicious
                        ? 'border-emerald-300 text-emerald-700 bg-emerald-50'
                        : 'border-rose-300 text-rose-700 bg-rose-50'
                    }`}
                  >
                    {r.is_suspicious ? 'Clear Flag' : 'Flag Suspicious'}
                  </button>
                </div>
              </div>

              <p className="text-sm text-slate-600">{r.description || 'No description'}</p>
              <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
                <span>Reporter: <strong className="text-slate-700">{r.reporter_name} ({r.reporter_email})</strong></span>
                <span>Category: <strong>{r.category || 'Other'}</strong></span>
                {r.location && <span>Location: <strong>{r.location}</strong></span>}
                <span>Completeness: <strong>{Math.round((r.completeness_score || 0) * 100)}%</strong></span>
              </div>
              {r.private_details && (
                <div className="rounded-xl bg-slate-100 px-3 py-2 text-xs text-slate-700">
                  <strong>Protected Private Details:</strong> {r.private_details}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
