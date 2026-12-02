import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import client from '../api/client.js'

export default function Notifications() {
  const [notes, setNotes] = useState([])
  const [loading, setLoading] = useState(true)

  function load() {
    setLoading(true)
    client
      .get('/notifications')
      .then((r) => setNotes(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(load, [])

  async function markRead(id) {
    await client.patch(`/notifications/${id}/read`)
    load()
  }

  async function markAll() {
    await client.post('/notifications/read-all')
    load()
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6 pb-12">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-navy-900">Notifications</h1>
          <p className="text-sm text-slate-500">
            Deduplicated alerts and follow-ups from FindMate&apos;s Notification &amp; Follow-up Agent.
          </p>
        </div>
        {notes.some((n) => !n.is_read) && (
          <button onClick={markAll} className="fm-btn-secondary text-xs">
            Mark all as read
          </button>
        )}
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading notifications…</p>
      ) : notes.length === 0 ? (
        <div className="fm-card p-8 text-center text-sm text-slate-500">No notifications yet.</div>
      ) : (
        <div className="space-y-3">
          {notes.map((n) => (
            <div
              key={n.id}
              className={`fm-card p-5 flex flex-wrap items-start justify-between gap-4 ${
                !n.is_read ? 'border-brand-500/40 bg-brand-50/30' : ''
              }`}
            >
              <div className="space-y-1 flex-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  {!n.is_read && <span className="w-2 h-2 rounded-full bg-brand-500" />}
                  <span className="font-display font-bold text-sm text-navy-900">{n.title}</span>
                  <span className="font-mono text-[10px] uppercase px-2 py-0.5 rounded bg-slate-100 text-slate-600">
                    {n.priority} · {n.category}
                  </span>
                </div>
                <p className="text-sm text-slate-600">{n.message}</p>
                <p className="text-[11px] text-slate-400">
                  {n.created_at ? new Date(n.created_at).toLocaleString() : ''}
                </p>
              </div>

              <div className="flex items-center gap-2">
                {n.link && (
                  <Link to={n.link} className="fm-btn-primary text-xs py-1.5 px-3">
                    Open
                  </Link>
                )}
                {!n.is_read && (
                  <button onClick={() => markRead(n.id)} className="fm-btn-secondary text-xs py-1.5 px-3">
                    Mark read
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
