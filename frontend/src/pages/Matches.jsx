import { useEffect, useState } from 'react'
import client from '../api/client.js'
import MatchCard from '../components/MatchCard.jsx'

export default function Matches() {
  const [matches, setMatches] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    client
      .get('/matches')
      .then((r) => setMatches(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  return (
    <div className="space-y-6 pb-12">
      <div>
        <h1 className="font-display text-2xl font-bold text-navy-900">Possible Matches</h1>
        <p className="text-sm text-slate-500">
          Hybrid multi-signal compatibility comparisons produced by the Investigation Agent. Scores indicate signal
          alignment (not calibrated probability).
        </p>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading matches…</p>
      ) : matches.length === 0 ? (
        <div className="fm-card p-8 text-center text-sm text-slate-500">
          No candidate matches found yet.
        </div>
      ) : (
        <div className="space-y-4">
          {matches.map((m) => <MatchCard key={m.id} match={m} />)}
        </div>
      )}
    </div>
  )
}
