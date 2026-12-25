import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Activity,
  Building2,
  CheckCircle2,
  FileBarChart2,
  LogOut,
  Send,
  Shield,
  SlidersHorizontal,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { api } from '../lib/api'
import { formatDateTime, healthColor } from '../lib/format'
import {
  EMPTY_SIGNALS,
  type AnalysisRun,
  type OperationalSignalOut,
  type OperationalSignalsSubmit,
  type PortalProfile,
} from '../types'
import { SignalsForm } from '../components/SignalsForm'
import { RunResultsPanel } from '../components/RunResultsPanel'
import { EmptyState, ErrorBanner, LoadingScreen } from '../components/ui'

type PortalTab = 'signals' | 'briefings' | 'profile'

export function PortalPage() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const [tab, setTab] = useState<PortalTab>('signals')
  const [profile, setProfile] = useState<PortalProfile | null>(null)
  const [signals, setSignals] = useState<OperationalSignalOut | null>(null)
  const [briefings, setBriefings] = useState<AnalysisRun[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [toast, setToast] = useState<string | null>(null)

  const [profileForm, setProfileForm] = useState({
    company_name: '',
    contact_name: '',
    phone: '',
    industry: '',
    city: '',
    state: '',
    notes: '',
    consent_accepted: false,
  })

  const loadAll = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [p, s, b] = await Promise.all([api.portalProfile(), api.portalSignals(), api.portalBriefings()])
      setProfile(p)
      setSignals(s)
      setBriefings(b)
      setProfileForm({
        company_name: p.company_name,
        contact_name: p.contact_name,
        phone: p.phone,
        industry: p.industry,
        city: p.city,
        state: p.state,
        notes: p.notes,
        consent_accepted: Boolean(p.consent_accepted_at),
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load portal data')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadAll()
  }, [loadAll])

  const flash = (msg: string) => {
    setToast(msg)
    window.setTimeout(() => setToast(null), 4000)
  }

  const handleSaveSignals = async (payload: OperationalSignalsSubmit) => {
    setError(null)
    try {
      const saved = await api.submitPortalSignals(payload)
      setSignals(saved)
      const p = await api.portalProfile()
      setProfile(p)
      flash(`Signal snapshot v${saved.version} saved (${saved.completeness_score}% complete).`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save signals')
    }
  }

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    try {
      const updated = await api.updatePortalProfile(profileForm)
      setProfile(updated)
      flash('Company profile updated.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update profile')
    }
  }

  const handleRequestReview = async () => {
    setError(null)
    try {
      await api.requestRiskReview()
      const p = await api.portalProfile()
      setProfile(p)
      flash('Risk review requested — the SENTINEX team has been notified.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to request review')
    }
  }

  const initialSignals: OperationalSignalsSubmit = signals
    ? {
        supplier_data: signals.supplier_data,
        inventory_data: signals.inventory_data,
        sales_data: signals.sales_data,
        finance_data: signals.finance_data,
        customer_signal_data: signals.customer_signal_data,
        weekly_revenue_series: signals.weekly_revenue_series,
        consent_accepted: Boolean(profile?.consent_accepted_at),
      }
    : EMPTY_SIGNALS

  return (
    <div className="min-h-screen bg-[#080C14] text-slate-100">
      <header className="sticky top-0 z-20 border-b border-slate-800/90 bg-[#0B101B]/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-cyan-500/40 bg-cyan-500/10 text-cyan-400">
              <Shield className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-bold text-slate-100">SENTINEX AI</p>
              <p className="text-[11px] text-cyan-400">SME Customer Portal · Isolated Workspace</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <p className="text-xs font-semibold text-slate-200">{profile?.company_name || user?.company_name}</p>
              <p className="text-[11px] text-slate-400">{user?.email}</p>
            </div>
            <button
              type="button"
              onClick={async () => {
                await logout()
                navigate('/login')
              }}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-300 hover:border-rose-500/40 hover:text-rose-200"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign Out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
        {loading ? (
          <LoadingScreen label="Loading your isolated SME workspace..." />
        ) : (
          <>
            {/* Status Header Card */}
            <div className="flex flex-col gap-4 rounded-2xl border border-slate-800 bg-[#0F1623] p-5 lg:flex-row lg:items-center lg:justify-between">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h1 className="text-xl font-bold text-slate-50">{profile?.company_name}</h1>
                  <span className="rounded-full border border-slate-700 bg-slate-900 px-2.5 py-0.5 text-[11px] text-slate-300">
                    {profile?.industry}
                  </span>
                </div>
                <p className="text-xs text-slate-400">
                  Snapshot v{profile?.latest_signal_version ?? 0} · Last updated:{' '}
                  {formatDateTime(profile?.last_submitted_at)}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-4">
                <div className="min-w-[140px]">
                  <div className="mb-1 flex justify-between text-[11px] text-slate-400">
                    <span>Signal Completeness</span>
                    <span className="font-semibold text-cyan-300 tabular-nums">
                      {profile?.completeness_score ?? 0}%
                    </span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-slate-800">
                    <div
                      className="h-full rounded-full bg-cyan-500 transition-all"
                      style={{ width: `${profile?.completeness_score ?? 0}%` }}
                    />
                  </div>
                </div>

                {profile?.latest_shared_health_score != null && (
                  <div className="rounded-xl border border-slate-700 bg-slate-900/70 px-3.5 py-2 text-center">
                    <p className="text-[10px] uppercase tracking-wider text-slate-400">Health Score</p>
                    <p className={`text-lg font-bold tabular-nums ${healthColor(profile.latest_shared_health_score)}`}>
                      {profile.latest_shared_health_score}/100
                    </p>
                  </div>
                )}

                <button
                  type="button"
                  disabled={profile?.review_requested}
                  onClick={() => void handleRequestReview()}
                  className="inline-flex items-center gap-2 rounded-xl border border-amber-500/40 bg-amber-500/15 px-4 py-2 text-xs font-semibold text-amber-200 transition hover:bg-amber-500/25 disabled:opacity-60"
                >
                  {profile?.review_requested ? (
                    <>
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Review Requested
                    </>
                  ) : (
                    <>
                      <Send className="h-3.5 w-3.5" />
                      Request Risk Review
                    </>
                  )}
                </button>
              </div>
            </div>

            {toast && (
              <div className="flex items-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-200">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                {toast}
              </div>
            )}
            {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

            {/* Tabs */}
            <div className="flex gap-2 border-b border-slate-800 pb-px">
              {(
                [
                  { id: 'signals', label: '5-Domain Signals', icon: SlidersHorizontal },
                  { id: 'briefings', label: `Shared Briefings (${briefings.length})`, icon: FileBarChart2 },
                  { id: 'profile', label: 'Company Profile', icon: Building2 },
                ] as const
              ).map((t) => {
                const Icon = t.icon
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setTab(t.id)}
                    className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition ${
                      tab === t.id
                        ? 'border-cyan-400 text-cyan-300'
                        : 'border-transparent text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                    {t.label}
                  </button>
                )
              })}
            </div>

            {tab === 'signals' && (
              <div className="rounded-2xl border border-slate-800 bg-[#0F1623] p-5">
                <div className="mb-4">
                  <h2 className="text-base font-semibold text-slate-100">Submit Operational Signals</h2>
                  <p className="text-xs text-slate-400">
                    Each submission creates a new versioned snapshot isolated strictly to your company workspace.
                  </p>
                </div>
                <SignalsForm
                  key={signals?.id || 'empty'}
                  initial={initialSignals}
                  onSubmit={handleSaveSignals}
                  submitLabel="Submit New Signal Snapshot"
                />
              </div>
            )}

            {tab === 'briefings' && (
              <div className="space-y-6">
                {briefings.length === 0 ? (
                  <EmptyState
                    icon={<Activity className="h-6 w-6" />}
                    title="No shared risk briefings yet"
                    description="Once the SENTINEX owner runs an analysis and toggles it visible for your workspace, your executive summary and recommendations will appear here."
                  />
                ) : (
                  briefings.map((run) => (
                    <div key={run.id} className="rounded-2xl border border-slate-800 bg-[#0D131F] p-5">
                      <RunResultsPanel
                        run={run}
                        weeklySeries={signals?.weekly_revenue_series}
                        readOnly
                      />
                    </div>
                  ))
                )}
              </div>
            )}

            {tab === 'profile' && (
              <form
                onSubmit={(e) => void handleSaveProfile(e)}
                className="space-y-4 rounded-2xl border border-slate-800 bg-[#0F1623] p-6"
              >
                <div className="grid gap-4 sm:grid-cols-2">
                  <label className="block space-y-1">
                    <span className="text-xs font-medium text-slate-300">Company Name</span>
                    <input
                      value={profileForm.company_name}
                      onChange={(e) => setProfileForm({ ...profileForm, company_name: e.target.value })}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="text-xs font-medium text-slate-300">Primary Contact</span>
                    <input
                      value={profileForm.contact_name}
                      onChange={(e) => setProfileForm({ ...profileForm, contact_name: e.target.value })}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="text-xs font-medium text-slate-300">Industry</span>
                    <input
                      value={profileForm.industry}
                      onChange={(e) => setProfileForm({ ...profileForm, industry: e.target.value })}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="text-xs font-medium text-slate-300">Phone</span>
                    <input
                      value={profileForm.phone}
                      onChange={(e) => setProfileForm({ ...profileForm, phone: e.target.value })}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="text-xs font-medium text-slate-300">City</span>
                    <input
                      value={profileForm.city}
                      onChange={(e) => setProfileForm({ ...profileForm, city: e.target.value })}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="text-xs font-medium text-slate-300">State</span>
                    <input
                      value={profileForm.state}
                      onChange={(e) => setProfileForm({ ...profileForm, state: e.target.value })}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                    />
                  </label>
                  <label className="block space-y-1 sm:col-span-2">
                    <span className="text-xs font-medium text-slate-300">Operational Context Notes</span>
                    <textarea
                      rows={3}
                      value={profileForm.notes}
                      onChange={(e) => setProfileForm({ ...profileForm, notes: e.target.value })}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                    />
                  </label>
                </div>

                <label className="flex items-start gap-2.5 text-xs text-slate-300">
                  <input
                    type="checkbox"
                    checked={profileForm.consent_accepted}
                    onChange={(e) => setProfileForm({ ...profileForm, consent_accepted: e.target.checked })}
                    className="mt-0.5 h-4 w-4 accent-cyan-500"
                  />
                  <span>Consent granted for automated multi-agent operational risk scoring.</span>
                </label>

                <div className="flex justify-end">
                  <button
                    type="submit"
                    className="rounded-xl bg-cyan-500 px-5 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
                  >
                    Save Profile
                  </button>
                </div>
              </form>
            )}
          </>
        )}
      </main>
    </div>
  )
}
