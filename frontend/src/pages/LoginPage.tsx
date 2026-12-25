import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { Building2, KeyRound, Loader2, Lock, Shield, Sparkles } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { ErrorBanner } from '../components/ui'

export function LoginPage() {
  const { login, signup } = useAuth()
  const navigate = useNavigate()

  const [portal, setPortal] = useState<'customer' | 'admin'>('customer')
  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  // Login fields
  const [email, setEmail] = useState('aarav@aaravretail.in')
  const [password, setPassword] = useState('AaravDemo#2026')

  // Signup fields (customer-only)
  const [fullName, setFullName] = useState('')
  const [companyName, setCompanyName] = useState('')
  const [industry, setIndustry] = useState('Retail & Distribution')
  const [city, setCity] = useState('')
  const [stateCode, setStateCode] = useState('')
  const [phone, setPhone] = useState('')

  const switchPortal = (target: 'customer' | 'admin') => {
    setPortal(target)
    setMode('login')
    setError(null)
    if (target === 'admin') {
      setEmail('owner@sentinex.ai')
      setPassword('SentinexAdmin#2026')
    } else {
      setEmail('aarav@aaravretail.in')
      setPassword('AaravDemo#2026')
    }
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    setBusy(true)
    try {
      if (portal === 'customer' && mode === 'signup') {
        await signup({
          email,
          password,
          full_name: fullName,
          company_name: companyName,
          industry,
          city,
          state: stateCode,
          phone,
        })
        navigate('/portal')
      } else {
        const user = await login(email, password, portal)
        navigate(user.role === 'admin' ? '/admin' : '/portal')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="bg-sentinex-grid relative flex min-h-screen flex-col items-center justify-center px-4 py-12">
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-b from-cyan-500/5 via-transparent to-transparent" />

      <div className="relative z-10 w-full max-w-md">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl border border-cyan-500/40 bg-cyan-500/10 text-cyan-400 shadow-lg shadow-cyan-500/10">
            <Shield className="h-6 w-6" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">SENTINEX AI</h1>
          <p className="mt-1 text-sm text-slate-400">
            Predictive Business Risk Intelligence &amp; Multi-Agent Orchestrator
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-[#0F1623]/95 p-6 shadow-2xl backdrop-blur">
          {/* Dual-Portal Switcher */}
          <div className="mb-5 grid grid-cols-2 gap-1.5 rounded-xl border border-slate-800 bg-[#080C14] p-1">
            <button
              type="button"
              onClick={() => switchPortal('customer')}
              className={`flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition ${
                portal === 'customer'
                  ? 'bg-cyan-500/15 text-cyan-300 shadow-sm'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Building2 className="h-3.5 w-3.5" />
              Customer Portal
            </button>
            <button
              type="button"
              onClick={() => switchPortal('admin')}
              className={`flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition ${
                portal === 'admin'
                  ? 'bg-amber-500/15 text-amber-300 shadow-sm'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <KeyRound className="h-3.5 w-3.5" />
              Owner (Admin)
            </button>
          </div>

          {portal === 'customer' && (
            <div className="mb-4 flex items-center justify-between text-xs text-slate-400">
              <span>{mode === 'login' ? 'Sign in to your SME workspace' : 'Register a new SME workspace'}</span>
              <button
                type="button"
                onClick={() => {
                  setMode(mode === 'login' ? 'signup' : 'login')
                  setError(null)
                }}
                className="font-semibold text-cyan-400 hover:text-cyan-300"
              >
                {mode === 'login' ? 'Create account' : 'Back to sign in'}
              </button>
            </div>
          )}

          {portal === 'admin' && (
            <div className="mb-4 flex items-center gap-2 rounded-lg border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
              <Lock className="h-3.5 w-3.5 shrink-0" />
              <span>Admin access is restricted to Platform Owners.</span>
            </div>
          )}

          {error && (
            <div className="mb-4">
              <ErrorBanner message={error} onDismiss={() => setError(null)} />
            </div>
          )}

          <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3.5">
            {portal === 'customer' && mode === 'signup' && (
              <>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="block space-y-1">
                    <span className="text-xs font-medium text-slate-300">Full Name</span>
                    <input
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                      placeholder="Priya Sharma"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="text-xs font-medium text-slate-300">Company Name</span>
                    <input
                      required
                      value={companyName}
                      onChange={(e) => setCompanyName(e.target.value)}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                      placeholder="Sharma Logistics"
                    />
                  </label>
                </div>
                <div className="grid gap-3 sm:grid-cols-3">
                  <label className="block space-y-1 sm:col-span-2">
                    <span className="text-xs font-medium text-slate-300">Industry</span>
                    <input
                      value={industry}
                      onChange={(e) => setIndustry(e.target.value)}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="text-xs font-medium text-slate-300">City</span>
                    <input
                      value={city}
                      onChange={(e) => setCity(e.target.value)}
                      placeholder="Pune"
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                    />
                  </label>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="block space-y-1">
                    <span className="text-xs font-medium text-slate-300">State</span>
                    <input
                      value={stateCode}
                      onChange={(e) => setStateCode(e.target.value)}
                      placeholder="MH"
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="text-xs font-medium text-slate-300">Phone</span>
                    <input
                      value={phone}
                      onChange={(e) => setPhone(e.target.value)}
                      placeholder="+91 98..."
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                    />
                  </label>
                </div>
              </>
            )}

            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-300">Work Email</span>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                placeholder="you@company.in"
              />
            </label>

            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-300">Password</span>
              <input
                type="password"
                required
                minLength={mode === 'signup' ? 8 : 4}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                placeholder="••••••••"
              />
            </label>

            <button
              type="submit"
              disabled={busy}
              className={`mt-2 flex w-full items-center justify-center gap-2 rounded-xl py-2.5 text-sm font-semibold transition disabled:opacity-60 ${
                portal === 'admin'
                  ? 'bg-amber-500 text-slate-950 hover:bg-amber-400'
                  : 'bg-cyan-500 text-slate-950 hover:bg-cyan-400'
              }`}
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {portal === 'customer' && mode === 'signup'
                ? 'Create SME Workspace'
                : portal === 'admin'
                  ? 'Enter Command Center'
                  : 'Sign In to Portal'}
            </button>
          </form>

          {mode === 'login' && (
            <div className="mt-5 border-t border-slate-800 pt-4 text-[11px] text-slate-400">
              <p className="mb-1.5 font-semibold text-slate-300">Pre-filled demo credentials:</p>
              <p className="font-mono">
                {portal === 'admin'
                  ? 'owner@sentinex.ai / SentinexAdmin#2026'
                  : 'aarav@aaravretail.in / AaravDemo#2026'}
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
