import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from 'recharts'
import {
  AlertTriangle,
  ArrowUpRight,
  Building2,
  CheckCircle2,
  Clock,
  HeartPulse,
  RefreshCw,
  TrendingDown,
} from 'lucide-react'
import { api } from '../../lib/api'
import { formatLakhs, healthColor, timeAgo } from '../../lib/format'
import type { PortfolioSummary } from '../../types'
import { ErrorBanner, ExecutionModeBadge, KpiCard, LoadingScreen, RunStatusPill } from '../../components/ui'

const SEV_COLORS: Record<string, string> = {
  HIGH: '#F43F5E',
  MEDIUM: '#F59E0B',
  LOW: '#10B981',
}

export function PortfolioPage() {
  const [data, setData] = useState<PortfolioSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      setData(await api.portfolio())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load portfolio metrics')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  if (loading) return <LoadingScreen label="Aggregating portfolio risk telemetry..." />

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">Portfolio Risk Intelligence</h1>
          <div className="mt-0.5 flex flex-wrap items-center gap-2 text-sm text-slate-400">
            <span>Cross-client exposure telemetry</span>
            <ExecutionModeBadge mode={data?.mode || 'mock'} />
          </div>
        </div>
        <button
          type="button"
          onClick={() => void load()}
          className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-medium text-slate-200 hover:border-cyan-500/50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {data && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
            <KpiCard
              label="Total Clients"
              value={data.total_clients}
              icon={<Building2 className="h-4 w-4" />}
              accent="cyan"
            />
            <KpiCard
              label="Avg Health"
              value={`${data.avg_health_score}/100`}
              icon={<HeartPulse className="h-4 w-4" />}
              accent={data.avg_health_score >= 80 ? 'emerald' : data.avg_health_score >= 65 ? 'amber' : 'rose'}
            />
            <KpiCard
              label="Revenue at Risk"
              value={formatLakhs(data.total_revenue_at_risk_lakhs)}
              sublabel="14-day window"
              icon={<TrendingDown className="h-4 w-4" />}
              accent="rose"
            />
            <KpiCard
              label="High Risks"
              value={data.total_high_risks}
              sublabel={`${data.total_active_risks} total active`}
              icon={<AlertTriangle className="h-4 w-4" />}
              accent="rose"
            />
            <KpiCard
              label="Review Queue"
              value={data.review_waiting_count}
              sublabel="Clients waiting"
              icon={<Clock className="h-4 w-4" />}
              accent="amber"
            />
            <KpiCard
              label="Actions Done"
              value={`${data.completed_recommendations}/${data.total_recommendations}`}
              icon={<CheckCircle2 className="h-4 w-4" />}
              accent="emerald"
            />
          </div>

          <div className="grid gap-5 lg:grid-cols-3">
            {/* Department Exposure */}
            <div className="rounded-2xl border border-slate-800 bg-[#0F1623] p-5 lg:col-span-2">
              <h2 className="mb-4 text-xs font-semibold uppercase tracking-wider text-slate-400">
                Exposure by Department (₹ Lakhs)
              </h2>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.domain_exposure} margin={{ top: 8, right: 12, left: -12, bottom: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                    <XAxis
                      dataKey="department"
                      stroke="#64748B"
                      fontSize={11}
                      angle={-15}
                      textAnchor="end"
                      interval={0}
                    />
                    <YAxis stroke="#64748B" fontSize={12} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0F172A',
                        border: '1px solid #334155',
                        borderRadius: '0.75rem',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="exposure_lakhs" name="Exposure (₹L)" fill="#06B6D4" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Severity Distribution */}
            <div className="rounded-2xl border border-slate-800 bg-[#0F1623] p-5">
              <h2 className="mb-4 text-xs font-semibold uppercase tracking-wider text-slate-400">
                Risk Severity Breakdown
              </h2>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.severity_distribution} margin={{ top: 8, right: 12, left: -20, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                    <XAxis dataKey="severity" stroke="#64748B" fontSize={12} />
                    <YAxis stroke="#64748B" fontSize={12} allowDecimals={false} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0F172A',
                        border: '1px solid #334155',
                        borderRadius: '0.75rem',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="count" name="Threats" radius={[6, 6, 0, 0]}>
                      {data.severity_distribution.map((entry) => (
                        <Cell key={entry.severity} fill={SEV_COLORS[entry.severity] || '#06B6D4'} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Drift vs Stock Cover Scatter */}
          <div className="rounded-2xl border border-slate-800 bg-[#0F1623] p-5">
            <h2 className="mb-1 text-xs font-semibold uppercase tracking-wider text-slate-400">
              Supplier Lead-Time Drift vs Stock Cover (days)
            </h2>
            <p className="mb-4 text-xs text-slate-500">
              Lower-right quadrant indicates highest supply-shock vulnerability.
            </p>
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart margin={{ top: 10, right: 20, left: -10, bottom: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                  <XAxis
                    type="number"
                    dataKey="lead_time_drift"
                    name="Lead-Time Drift"
                    unit="d"
                    stroke="#64748B"
                    fontSize={12}
                  />
                  <YAxis
                    type="number"
                    dataKey="stock_cover"
                    name="Stock Cover"
                    unit="d"
                    stroke="#64748B"
                    fontSize={12}
                  />
                  <ZAxis type="number" dataKey="health_score" range={[100, 360]} name="Health Score" />
                  <Tooltip
                    cursor={{ strokeDasharray: '3 3', stroke: '#475569' }}
                    contentStyle={{
                      backgroundColor: '#0F172A',
                      border: '1px solid #334155',
                      borderRadius: '0.75rem',
                      fontSize: '12px',
                    }}
                  />
                  <Scatter name="SME Clients" data={data.drift_vs_cover} fill="#F59E0B" />
                </ScatterChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Client Quick Table */}
          <div className="overflow-hidden rounded-2xl border border-slate-800 bg-[#0F1623]">
            <div className="flex items-center justify-between border-b border-slate-800 px-5 py-3.5">
              <h2 className="text-sm font-semibold text-slate-100">Client Risk Watchlist</h2>
              <Link to="/admin/clients" className="text-xs font-medium text-cyan-400 hover:text-cyan-300">
                View directory →
              </Link>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-800 bg-[#0B1120] text-[11px] uppercase tracking-wider text-slate-400">
                  <tr>
                    <th className="px-5 py-3">Client</th>
                    <th className="px-4 py-3">Health</th>
                    <th className="px-4 py-3">Exposure</th>
                    <th className="px-4 py-3">High Risks</th>
                    <th className="px-4 py-3">Latest Run</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80">
                  {data.clients.map((c) => (
                    <tr key={c.id} className="transition hover:bg-slate-800/40">
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-2">
                          <Link
                            to={`/admin/clients/${c.id}`}
                            className="font-semibold text-slate-100 hover:text-cyan-300"
                          >
                            {c.company_name}
                          </Link>
                          {c.review_requested && (
                            <span className="rounded-full border border-amber-500/40 bg-amber-500/15 px-2 py-0.5 text-[10px] font-semibold text-amber-300">
                              Review
                            </span>
                          )}
                          {c.is_offline && (
                            <span className="rounded-full border border-slate-600 bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300">
                              Offline
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-slate-400">
                          {c.industry} · {c.city}, {c.state}
                        </p>
                      </td>
                      <td className={`px-4 py-3.5 font-bold tabular-nums ${healthColor(c.latest_health_score)}`}>
                        {c.latest_health_score != null ? `${c.latest_health_score}/100` : '—'}
                      </td>
                      <td className="px-4 py-3.5 font-medium text-rose-300 tabular-nums">
                        {formatLakhs(c.latest_revenue_at_risk_lakhs)}
                      </td>
                      <td className="px-4 py-3.5 tabular-nums text-slate-200">
                        {c.high_risk_count} / {c.active_risk_count}
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex items-center gap-2">
                          <RunStatusPill status={c.latest_run_status} />
                          <span className="text-xs text-slate-500">{timeAgo(c.latest_run_at)}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <Link
                          to={`/admin/clients/${c.id}`}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs font-medium text-cyan-300 hover:border-cyan-500/50 hover:bg-cyan-500/10"
                        >
                          Open <ArrowUpRight className="h-3.5 w-3.5" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
