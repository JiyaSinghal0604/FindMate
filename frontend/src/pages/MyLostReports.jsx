import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import client from '../api/client.js'
import ItemCard from '../components/ItemCard.jsx'

export default function MyLostReports() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)

  function load() {
    setLoading(true)
    client
      .get('/items/lost')
      .then((r) => setItems(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(load, [])

  return (
    <div className="space-y-6 pb-12">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-navy-900">My Lost Reports</h1>
          <p className="text-sm text-slate-500">Track investigation status, clarify missing signals, or re-run matching.</p>
        </div>
        <Link to="/report-lost" className="fm-btn-primary text-xs">+ Report Lost Item</Link>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading lost reports…</p>
      ) : items.length === 0 ? (
        <div className="fm-card p-8 text-center space-y-3">
          <p className="text-sm text-slate-600">You haven&apos;t submitted any lost item reports yet.</p>
          <Link to="/report-lost" className="fm-btn-primary text-xs">Submit your first lost report</Link>
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((item) => <ItemCard key={item.id} item={item} onUpdated={load} />)}
        </div>
      )}
    </div>
  )
}
