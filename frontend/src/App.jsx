import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import Navbar from './components/Navbar.jsx'
import ProtectedRoute from './components/ProtectedRoute.jsx'
import { AuthProvider } from './context/AuthContext.jsx'

import Landing from './pages/Landing.jsx'
import HowItWorks from './pages/HowItWorks.jsx'
import Login from './pages/Login.jsx'
import Signup from './pages/Signup.jsx'
import ReportLost from './pages/ReportLost.jsx'
import ReportFound from './pages/ReportFound.jsx'

import Dashboard from './pages/Dashboard.jsx'
import MyLostReports from './pages/MyLostReports.jsx'
import MyFoundReports from './pages/MyFoundReports.jsx'
import Matches from './pages/Matches.jsx'
import Verification from './pages/Verification.jsx'
import Notifications from './pages/Notifications.jsx'
import Profile from './pages/Profile.jsx'
import AgentActivity from './pages/AgentActivity.jsx'

import AdminDashboard from './pages/AdminDashboard.jsx'
import AdminLogin from './pages/AdminLogin.jsx'
import AdminReports from './pages/AdminReports.jsx'
import AdminMatchQueue from './pages/AdminMatchQueue.jsx'
import AdminVerifications from './pages/AdminVerifications.jsx'
import AdminHandovers from './pages/AdminHandovers.jsx'
import AdminAuditLogs from './pages/AdminAuditLogs.jsx'

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <div className="min-h-screen flex flex-col bg-surface">
          <Navbar />
          <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 pt-8">
            <Routes>
              {/* Public */}
              <Route path="/" element={<Landing />} />
              <Route path="/how-it-works" element={<HowItWorks />} />
              <Route path="/login" element={<Login />} />
              <Route path="/signup" element={<Signup />} />
              <Route path="/report-lost" element={<ReportLost />} />
              <Route path="/report-found" element={<ReportFound />} />

              {/* User */}
              <Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
              <Route path="/my-lost" element={<ProtectedRoute><MyLostReports /></ProtectedRoute>} />
              <Route path="/my-found" element={<ProtectedRoute><MyFoundReports /></ProtectedRoute>} />
              <Route path="/matches" element={<ProtectedRoute><Matches /></ProtectedRoute>} />
              <Route path="/verification" element={<ProtectedRoute><Verification /></ProtectedRoute>} />
              <Route path="/verification/:matchId" element={<ProtectedRoute><Verification /></ProtectedRoute>} />
              <Route path="/notifications" element={<ProtectedRoute><Notifications /></ProtectedRoute>} />
              <Route path="/profile" element={<ProtectedRoute><Profile /></ProtectedRoute>} />
              <Route path="/agents" element={<ProtectedRoute><AgentActivity /></ProtectedRoute>} />

              {/* Admin */}
              <Route path="/admin/login" element={<AdminLogin />} />
              <Route path="/admin" element={<ProtectedRoute requireAdmin><AdminDashboard /></ProtectedRoute>} />
              <Route path="/admin/reports" element={<ProtectedRoute requireAdmin><AdminReports /></ProtectedRoute>} />
              <Route path="/admin/matches" element={<ProtectedRoute requireAdmin><AdminMatchQueue /></ProtectedRoute>} />
              <Route path="/admin/agents" element={<ProtectedRoute requireAdmin><AgentActivity adminMode /></ProtectedRoute>} />
              <Route path="/admin/verifications" element={<ProtectedRoute requireAdmin><AdminVerifications /></ProtectedRoute>} />
              <Route path="/admin/handovers" element={<ProtectedRoute requireAdmin><AdminHandovers /></ProtectedRoute>} />
              <Route path="/admin/audit" element={<ProtectedRoute requireAdmin><AdminAuditLogs /></ProtectedRoute>} />

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </main>
        </div>
      </BrowserRouter>
    </AuthProvider>
  )
}
