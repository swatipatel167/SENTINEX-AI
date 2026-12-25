import type { ReactNode } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import { AdminLayout } from './components/AdminLayout'
import { LoadingScreen } from './components/ui'
import { LoginPage } from './pages/LoginPage'
import { PortalPage } from './pages/PortalPage'
import { PortfolioPage } from './pages/admin/PortfolioPage'
import { ClientsPage } from './pages/admin/ClientsPage'
import { ClientDetailPage } from './pages/admin/ClientDetailPage'
import { AgentsPage } from './pages/admin/AgentsPage'
import { RunsAuditPage } from './pages/admin/RunsAuditPage'
import type { UserRole } from './types'

function RequireRole({ role, children }: { role: UserRole; children: ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) return <LoadingScreen label="Verifying session..." />
  if (!user) return <Navigate to="/login" replace />
  if (user.role !== role) {
    return <Navigate to={user.role === 'admin' ? '/admin' : '/portal'} replace />
  }
  return <>{children}</>
}

function HomeRedirect() {
  const { user, loading } = useAuth()
  if (loading) return <LoadingScreen label="Starting SENTINEX AI..." />
  if (!user) return <Navigate to="/login" replace />
  return <Navigate to={user.role === 'admin' ? '/admin' : '/portal'} replace />
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<HomeRedirect />} />
          <Route path="/login" element={<LoginPage />} />

          <Route
            path="/portal"
            element={
              <RequireRole role="customer">
                <PortalPage />
              </RequireRole>
            }
          />

          <Route
            path="/admin"
            element={
              <RequireRole role="admin">
                <AdminLayout />
              </RequireRole>
            }
          >
            <Route index element={<PortfolioPage />} />
            <Route path="clients" element={<ClientsPage />} />
            <Route path="clients/:clientId" element={<ClientDetailPage />} />
            <Route path="agents" element={<AgentsPage />} />
            <Route path="runs" element={<RunsAuditPage />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
