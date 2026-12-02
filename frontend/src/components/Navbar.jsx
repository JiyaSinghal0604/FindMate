import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import client from '../api/client.js'
import { useAuth } from '../context/AuthContext.jsx'

export default function Navbar() {
  const { user, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const [unread, setUnread] = useState(0)

  useEffect(() => {
    if (!user) {
      setUnread(0)
      return
    }
    client
      .get('/notifications')
      .then((r) => setUnread(r.data.filter((n) => !n.is_read).length))
      .catch(() => {})
  }, [user, location.pathname])

  const isActive = (path) =>
    location.pathname === path || (path !== '/' && location.pathname.startsWith(path))

  const linkClass = (path) =>
    `px-3 py-1.5 rounded-lg text-sm font-medium transition ${
      isActive(path)
        ? 'bg-brand-500/20 text-white border border-brand-500/40'
        : 'text-slate-300 hover:text-white hover:bg-white/5'
    }`

  function handleLogout() {
    logout()
    navigate('/login')
  }

  return (
    <header className="sticky top-0 z-30 bg-navy-900/95 backdrop-blur border-b border-white/10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        <div className="flex items-center gap-6">
          <Link to={user?.role === 'admin' ? '/admin' : user ? '/dashboard' : '/'} className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-brand-500 to-violet-500 flex items-center justify-center text-white font-display font-bold text-sm shadow-md">
              FM
            </div>
            <div>
              <span className="font-display font-bold text-white tracking-tight text-lg">FindMate</span>
              <span className="hidden lg:inline-block ml-2 text-[11px] uppercase tracking-widest text-brand-100/70 font-medium">
                Investigation Agent
              </span>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-1">
            {!user && (
              <>
                <Link to="/" className={linkClass('/')}>Home</Link>
                <Link to="/how-it-works" className={linkClass('/how-it-works')}>How It Works</Link>
                <Link to="/report-lost" className={linkClass('/report-lost')}>Report Lost</Link>
                <Link to="/report-found" className={linkClass('/report-found')}>Report Found</Link>
              </>
            )}

            {user && user.role !== 'admin' && (
              <>
                <Link to="/dashboard" className={linkClass('/dashboard')}>Dashboard</Link>
                <Link to="/report-lost" className={linkClass('/report-lost')}>Report Lost</Link>
                <Link to="/report-found" className={linkClass('/report-found')}>Report Found</Link>
                <Link to="/my-lost" className={linkClass('/my-lost')}>My Lost</Link>
                <Link to="/my-found" className={linkClass('/my-found')}>My Found</Link>
                <Link to="/matches" className={linkClass('/matches')}>Matches</Link>
                <Link to="/verification" className={linkClass('/verification')}>Verification</Link>
                <Link to="/agents" className={linkClass('/agents')}>Agent Monitor</Link>
              </>
            )}

            {user && user.role === 'admin' && (
              <>
                <Link to="/admin" className={linkClass('/admin')}>Admin Hub</Link>
                <Link to="/admin/reports" className={linkClass('/admin/reports')}>Reports</Link>
                <Link to="/admin/matches" className={linkClass('/admin/matches')}>Match Queue</Link>
                <Link to="/admin/agents" className={linkClass('/admin/agents')}>Agent Monitor</Link>
                <Link to="/admin/verifications" className={linkClass('/admin/verifications')}>Verifications</Link>
                <Link to="/admin/handovers" className={linkClass('/admin/handovers')}>Handovers</Link>
                <Link to="/admin/audit" className={linkClass('/admin/audit')}>Audit Logs</Link>
              </>
            )}
          </nav>
        </div>

        <div className="flex items-center gap-2.5">
          {!user ? (
            <>
              <Link to="/admin/login" className="px-3 py-1.5 rounded-lg text-xs font-semibold text-violet-300 hover:text-white hover:bg-white/5 border border-violet-500/30 transition">
                Admin Login
              </Link>
              <Link to="/login" className="px-3.5 py-1.5 rounded-lg text-sm font-medium text-slate-200 hover:text-white hover:bg-white/5 transition">
                Log in
              </Link>
              <Link to="/signup" className="fm-btn-primary py-1.5 px-3.5 text-sm">
                Get Started
              </Link>
            </>
          ) : (
            <>
              <Link
                to="/notifications"
                className="relative px-3 py-1.5 rounded-lg text-sm text-slate-200 hover:text-white hover:bg-white/5 transition"
                title="Notifications"
              >
                <span>Alerts</span>
                {unread > 0 && (
                  <span className="ml-1.5 inline-flex items-center justify-center px-1.5 py-0.5 text-[11px] font-bold rounded-full bg-brand-500 text-white">
                    {unread}
                  </span>
                )}
              </Link>
              <Link
                to="/profile"
                className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white/5 border border-white/10 text-xs text-slate-200 hover:bg-white/10 transition"
              >
                <span className={`w-2 h-2 rounded-full ${user.role === 'admin' ? 'bg-violet-400' : 'bg-emerald-400'}`} />
                <span className="font-medium truncate max-w-[120px]">{user.full_name}</span>
                {user.role === 'admin' && (
                  <span className="text-[10px] uppercase tracking-wider bg-violet-500/30 text-violet-200 px-1.5 py-0.5 rounded">
                    Admin
                  </span>
                )}
              </Link>
              <button
                onClick={handleLogout}
                className="px-3 py-1.5 rounded-lg text-xs font-medium text-slate-400 hover:text-white hover:bg-white/5 transition"
              >
                Log out
              </button>
            </>
          )}
        </div>
      </div>
    </header>
  )
}
