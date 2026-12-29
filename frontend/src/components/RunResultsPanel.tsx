import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { ArrowRight, CheckCircle2, Clock, ShieldCheck, TrendingDown } from 'lucide-react'
import { formatDateTime, formatINR, formatLakhs, healthBg, healthColor } from '../lib/format'
import type { AnalysisRun, CascadeStep, RecommendationStatus, WeeklyRevenuePoint } from '../types'
import { ExecutionModeBadge, SeverityBadge } from './ui'

const PRIORITY_RANK: Record<string, number> = { HIGH: 0, MEDIUM: 1, LOW: 2 }

export function RunResultsPanel({
  run,
  weeklySeries,
  onUpdateRecStatus,
  readOnly = false,
}: {
  run: AnalysisRun
  weeklySeries?: WeeklyRevenuePoint[]
  onUpdateRecStatus?: (recId: string, status: RecommendationStatus) => Promise<void>
  readOnly?: boolean
}) {
  const firstChain = Array.isArray(run.agent_outputs?.correlated_chains)
    ? run.agent_outputs.correlated_chains[0]
    : undefined
  const fallbackChain: CascadeStep[] = Array.isArray(firstChain)
    ? firstChain
    : firstChain?.chain || []
  const cascade =
    run.risk_items.find((r) => r.cascade_chain && r.cascade_chain.length > 0)?.cascade_chain ||
    fallbackChain

  const meta = run.agent_outputs?.correlation_meta
  const sortedRecs = [...run.recommendations].sort((a, b) => {
    const pDiff = (PRIORITY_RANK[a.priority.toUpperCase()] ?? 3) - (PRIORITY_RANK[b.priority.toUpperCase()] ?? 3)
    if (pDiff !== 0) return pDiff
    return b.estimated_protected_inr - a.estimated_protected_inr
  })
  const totalProtected = sortedRecs.reduce((sum, r) => sum + (r.estimated_protected_inr || 0), 0)
  const revenueData =
    weeklySeries && weeklySeries.length > 0
      ? weeklySeries
      : ((run.payload_sent?.signals as Record<string, unknown> | undefined)?.weekly_revenue_series as
          | WeeklyRevenuePoint[]
          | undefined) || []

  return (
    <div className="space-y-5">
      {/* Executive Summary Banner */}
      <div className="grid gap-4 lg:grid-cols-3">
        <div className={`rounded-xl border p-5 ${healthBg(run.health_score)}`}>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-300">Business Health Score</p>
          <div className="mt-2 flex items-baseline gap-2.5">
            <span className={`text-4xl font-bold tabular-nums ${healthColor(run.health_score)}`}>
              {run.health_score}
            </span>
            <span className="text-sm text-slate-400">/ 100</span>
            <span
              className={`ml-auto rounded-full px-2 py-0.5 text-xs font-semibold tabular-nums ${
                run.health_delta >= 0
                  ? 'bg-emerald-500/20 text-emerald-300'
                  : 'bg-rose-500/20 text-rose-300'
              }`}
            >
              {run.health_delta >= 0 ? '+' : ''}
              {run.health_delta.toFixed(1)} pts
            </span>
          </div>
          <div className="mt-2.5 flex flex-wrap items-center gap-2 text-xs text-slate-400">
            <span>{formatDateTime(run.completed_at || run.created_at)}</span>
            <ExecutionModeBadge mode={run.mode} />
          </div>
        </div>

        <div className="rounded-xl border border-rose-500/25 bg-rose-500/5 p-5">
          <div className="flex items-center justify-between">
            <p className="text-xs font-medium uppercase tracking-wider text-rose-200/90">
              Revenue at Risk ({run.exposure_window_days}d)
            </p>
            <TrendingDown className="h-4 w-4 text-rose-400" />
          </div>
          <p className="mt-2 text-3xl font-bold text-rose-300 tabular-nums">
            {formatLakhs(run.revenue_at_risk_lakhs)}
          </p>
          {meta && (
            <p className="mt-2 text-xs text-slate-400 tabular-nums">
              Confidence {meta.confidence_pct ?? 90}% · Lag {meta.lag_days ?? 14}d
              {meta.pearson_r != null ? ` · Trend r=${meta.pearson_r}` : ''}
              {meta.propagation_links != null ? ` · ${meta.propagation_links} links` : ''}
            </p>
          )}
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0F1623] p-5">
          <p className="text-xs font-medium uppercase tracking-wider text-cyan-300">Executive Synthesis</p>
          <p className="mt-2 text-sm leading-relaxed text-slate-200">
            {run.agent_outputs?.executive_summary || 'Multi-agent risk correlation completed cleanly.'}
          </p>
        </div>
      </div>

      {/* Correlated Cascade Chain */}
      {cascade.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-[#0F1623] p-5">
          <div className="mb-3 flex items-center justify-between">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Correlated Cross-Functional Risk Chain
            </h4>
            <span className="font-mono text-[11px] text-cyan-400">{run.session_namespace}</span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {cascade.map((node, idx) => (
              <div key={`${node.node}-${idx}`} className="flex items-center gap-2">
                <div className="rounded-lg border border-slate-700 bg-slate-900/90 px-3 py-2">
                  <div className="flex items-center gap-2">
                    <span className="flex h-4 w-4 items-center justify-center rounded-full bg-cyan-500/20 font-mono text-[10px] font-bold text-cyan-300">
                      {node.step ?? idx + 1}
                    </span>
                    <span className="text-xs font-semibold text-slate-100">{node.node}</span>
                    {node.status && <SeverityBadge severity={node.status} />}
                  </div>
                  {node.metric && (
                    <p className="mt-0.5 pl-6 font-mono text-[11px] text-slate-400">{node.metric}</p>
                  )}
                </div>
                {idx < cascade.length - 1 && <ArrowRight className="h-4 w-4 shrink-0 text-cyan-500/70" />}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Weekly Revenue Chart */}
      {revenueData.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-[#0F1623] p-5">
          <h4 className="mb-4 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Weekly Revenue: Actual vs Baseline (₹ Lakhs)
          </h4>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={revenueData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <defs>
                  <linearGradient id="actualGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#06B6D4" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#06B6D4" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="week" stroke="#64748B" fontSize={12} />
                <YAxis stroke="#64748B" fontSize={12} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0F172A',
                    border: '1px solid #334155',
                    borderRadius: '0.75rem',
                    fontSize: '12px',
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="baseline_lakhs"
                  name="Baseline (₹L)"
                  stroke="#64748B"
                  strokeDasharray="4 4"
                  fill="none"
                  strokeWidth={2}
                />
                <Area
                  type="monotone"
                  dataKey="actual_lakhs"
                  name="Actual (₹L)"
                  stroke="#06B6D4"
                  fill="url(#actualGrad)"
                  strokeWidth={2.5}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Ranked Risk Items */}
      <div>
        <h4 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
          Ranked Risk Threats ({run.risk_items.length})
        </h4>
        <div className="grid gap-3 md:grid-cols-2">
          {run.risk_items.map((r) => (
            <div
              key={r.id}
              className="rounded-xl border border-slate-800 bg-[#0F1623] p-4 transition hover:border-slate-700"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h5 className="text-sm font-semibold text-slate-100">{r.title}</h5>
                  <p className="text-[11px] text-slate-400">{r.department}</p>
                </div>
                <SeverityBadge severity={r.severity} />
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-3 text-xs tabular-nums">
                <span className="rounded-md bg-slate-900 px-2 py-1 font-medium text-cyan-300">
                  {r.probability_pct}% prob
                </span>
                <span className="rounded-md bg-slate-900 px-2 py-1 font-medium text-rose-300">
                  {formatINR(r.impact_amount_inr)}
                </span>
                <span className="inline-flex items-center gap-1 text-slate-400">
                  <Clock className="h-3 w-3" /> {r.forecast_horizon}
                </span>
              </div>
              {r.contributing_signals.length > 0 && (
                <ul className="mt-3 space-y-1 border-t border-slate-800/80 pt-2.5 text-xs text-slate-400">
                  {r.contributing_signals.map((sig, i) => (
                    <li key={i} className="flex items-start gap-1.5">
                      <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-cyan-400" />
                      <span>{sig}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Recommendations */}
      {sortedRecs.length > 0 && (
        <div>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Prioritized Action Plan ({sortedRecs.length})
            </h4>
            {totalProtected > 0 && (
              <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300 tabular-nums">
                <ShieldCheck className="h-3.5 w-3.5" />
                Total Est. Protected: {formatINR(totalProtected)}
              </span>
            )}
          </div>
          <div className="space-y-2.5">
            {sortedRecs.map((rec) => (
              <div
                key={rec.id}
                className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-[#0F1623] p-4 sm:flex-row sm:items-start sm:justify-between"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <SeverityBadge severity={rec.priority} />
                    <h5 className="text-sm font-semibold text-slate-100">{rec.title}</h5>
                  </div>
                  <p className="text-xs text-slate-300">{rec.suggested_action}</p>
                  {rec.rationale && <p className="text-[11px] text-slate-400">{rec.rationale}</p>}
                  <div className="flex flex-wrap items-center gap-3 pt-1 text-[11px] text-slate-400">
                    <span>Owner: {rec.owner_role}</span>
                    <span className="inline-flex items-center gap-1 text-emerald-400 tabular-nums">
                      <ShieldCheck className="h-3.5 w-3.5" />
                      Protects ~{formatINR(rec.estimated_protected_inr)}
                    </span>
                  </div>
                </div>
                <div className="shrink-0">
                  {readOnly || !onUpdateRecStatus ? (
                    <span className="inline-flex items-center gap-1 rounded-full border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] font-medium capitalize text-slate-300">
                      {rec.status === 'completed' && <CheckCircle2 className="h-3 w-3 text-emerald-400" />}
                      {rec.status.replace('_', ' ')}
                    </span>
                  ) : (
                    <select
                      value={rec.status}
                      onChange={(e) => void onUpdateRecStatus(rec.id, e.target.value as RecommendationStatus)}
                      className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-100 outline-none focus:border-cyan-500"
                    >
                      <option value="open">Open</option>
                      <option value="in_progress">In Progress</option>
                      <option value="completed">Completed</option>
                    </select>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
