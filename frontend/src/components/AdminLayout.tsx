import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import {
  Activity,
  Bot,
  Building2,
  LayoutDashboard,
  LogOut,
  Shield,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const NAV_ITEMS = [
  { to: '/admin', label: 'Portfolio', icon: LayoutDashboard, end: true },
  { to: '/admin/clients', label: 'Clients', icon: Building2, end: false },
  { to: '/admin/agents', label: 'AI Agents', icon: Bot, end: false },
  { to: '/admin/runs', label: 'Audit Log', icon: Activity, end: false },
]

export function AdminLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  return (
    <div className="flex min-h-screen bg-[#080C14] text-slate-100">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-800/90 bg-[#0B101B] md:flex">
        <div className="flex items-center gap-2.5 border-b border-slate-800/90 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-cyan-500/40 bg-cyan-500/10 text-cyan-400">
            <Shield className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-bold tracking-tight text-slate-100">SENTINEX AI</p>
            <p className="text-[11px] font-medium text-cyan-400">Owner Command Center</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                    isActive
                      ? 'border border-cyan-500/30 bg-cyan-500/10 text-cyan-300'
                      : 'border border-transparent text-slate-400 hover:bg-slate-800/60 hover:text-slate-100'
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </NavLink>
            )
          })}
        </nav>

        <div className="border-t border-slate-800/90 p-4">
          <div className="mb-3 rounded-lg bg-slate-900/70 px-3 py-2">
            <p className="truncate text-xs font-semibold text-slate-200">{user?.full_name}</p>
            <p className="truncate text-[11px] text-slate-400">{user?.email}</p>
          </div>
          <button
            type="button"
            onClick={() => void handleLogout()}
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700 px-3 py-2 text-xs font-medium text-slate-300 transition hover:border-rose-500/40 hover:bg-rose-500/10 hover:text-rose-200"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Mobile nav bar */}
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-[#0B101B] px-4 py-3 md:hidden">
          <div className="flex items-center gap-2">
            <Shield className="h-5 w-5 text-cyan-400" />
            <span className="text-sm font-bold">SENTINEX AI</span>
          </div>
          <div className="flex flex-wrap items-center gap-1">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `rounded-lg px-2.5 py-1.5 text-xs font-medium ${
                    isActive ? 'bg-cyan-500/15 text-cyan-300' : 'text-slate-400'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
            <button
              type="button"
              onClick={() => void handleLogout()}
              className="ml-1 rounded-lg p-1.5 text-slate-400 hover:text-rose-300"
              aria-label="Sign out"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
