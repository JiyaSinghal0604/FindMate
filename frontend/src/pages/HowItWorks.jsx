import { Link } from 'react-router-dom'

const STAGES = [
  'RECEIVE GOAL',
  'UNDERSTAND',
  'PLAN',
  'SELECT AGENT',
  'SELECT TOOL',
  'EXECUTE',
  'OBSERVE',
  'EVALUATE',
  'REPLAN',
  'VERIFY',
  'REQUEST HUMAN APPROVAL',
  'COMPLETE / ESCALATE',
]

const TOOLS = [
  ['semantic_text_search', 'SentenceTransformer cosine comparison over normalized item embeddings'],
  ['image_similarity', 'CLIP visual comparison & adaptive handling when photographs are missing'],
  ['category_comparison', 'Exact and related-category compatibility graph'],
  ['color_brand_comparison', 'Color synonym mapping + RapidFuzz brand similarity & conflict detection'],
  ['location_proximity', 'Campus zone normalization & fuzzy spatial overlap'],
  ['time_proximity', 'Chronological plausibility & decay scoring across lost/found dates'],
  ['candidate_ranking', 'Pandas/NumPy re-normalized aggregation & multi-candidate ambiguity detection'],
  ['evidence_comparison', 'Structured supporting, contradictory, and missing evidence audit'],
]

export default function HowItWorks() {
  return (
    <div className="space-y-10 max-w-5xl mx-auto pb-12">
      <div className="fm-card-dark p-8 sm:p-10 space-y-3">
        <p className="text-xs font-mono uppercase tracking-widest text-indigo-300">System Architecture</p>
        <h1 className="font-display text-3xl font-bold">How FindMate Investigates</h1>
        <p className="text-slate-300 text-sm sm:text-base max-w-3xl">
          Every lost or found report launches a stateful investigation managed by the Central Orchestrator.
          All similarity scores are computed by deterministic Python tools — never hallucinated by an LLM — and
          every tool decision is persisted for live inspection.
        </p>
      </div>

      <section className="fm-card p-6 sm:p-8 space-y-4">
        <h2 className="font-display text-xl font-bold text-navy-900">12-Stage Orchestration Lifecycle</h2>
        <div className="flex flex-wrap gap-2">
          {STAGES.map((s, idx) => (
            <div
              key={s}
              className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-50 border border-slate-200 text-xs font-mono text-navy-900"
            >
              <span className="text-brand-600 font-bold">{String(idx + 1).padStart(2, '0')}</span>
              <span>{s}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="fm-card p-6 sm:p-8 space-y-4">
        <h2 className="font-display text-xl font-bold text-navy-900">Dynamic Investigation Tools</h2>
        <p className="text-sm text-slate-600">
          The Investigation Agent dynamically chooses tools from this allowlisted registry with timeouts, retry
          caps, and duplicate-action prevention:
        </p>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {TOOLS.map(([name, desc]) => (
            <div key={name} className="rounded-xl border border-slate-200 p-4 bg-slate-50/70">
              <p className="font-mono text-xs font-semibold text-brand-700">{name}</p>
              <p className="text-sm text-slate-600 mt-1">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      <div className="flex flex-wrap gap-3">
        <Link to="/report-lost" className="fm-btn-primary">Report a Lost Item</Link>
        <Link to="/report-found" className="fm-btn-secondary">Report a Found Item</Link>
        <Link to="/signup" className="fm-btn-dark">Create Account</Link>
      </div>
    </div>
  )
}
