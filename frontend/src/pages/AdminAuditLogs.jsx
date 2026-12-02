import { useEffect, useState } from 'react'
import client from '../api/client.js'

export default function AdminAuditLogs() {
  const [logs, setLogs] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    client
      .get('/admin/audit-logs')
      .then((r) => setLogs(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  return (
    <div className="space-y-6 pb-12">
      <div>
        <h1 className="font-display text-2xl font-bold text-navy-900">Audit Logs</h1>
        <p className="text-sm text-slate-500">Immutable record of authentication, escalations, flags, and handover approvals.</p>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading audit logs…</p>
      ) : (
        <div className="fm-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase font-mono">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">Actor</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Target</th>
                  <th className="px-4 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {logs.map((l) => (
                  <tr key={l.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono text-slate-500 whitespace-nowrap">
                      {l.created_at ? new Date(l.created_at).toLocaleString() : ''}
                    </td>
                    <td className="px-4 py-3 font-medium text-navy-900">{l.actor_email || `User #${l.actor_user_id}`}</td>
                    <td className="px-4 py-3 font-mono text-brand-700 font-semibold">{l.action}</td>
                    <td className="px-4 py-3 font-mono text-slate-600">{l.target_type} #{l.target_id}</td>
                    <td className="px-4 py-3 font-mono text-slate-500 max-w-xs truncate">
                      {JSON.stringify(l.details || {})}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
