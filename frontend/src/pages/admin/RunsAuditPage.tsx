import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Eye, EyeOff, Loader2, RefreshCw, RotateCcw } from 'lucide-react'
import { api } from '../../lib/api'
import { formatDateTime, formatLakhs, healthColor } from '../../lib/format'
import type { AnalysisRun } from '../../types'
import { ErrorBanner, ExecutionModeBadge, LoadingScreen, Modal, RunStatusPill } from '../../components/ui'

export function RunsAuditPage() {
  const [runs, setRuns] = useState<AnalysisRun[]>([])
  const [statusFilter, setStatusFilter] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [retryingId, setRetryingId] = useState<string | null>(null)
  const [inspectRun, setInspectRun] = useState<AnalysisRun | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      setRuns(await api.listRuns({ status: statusFilter }))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load audit runs')
    } finally {
      setLoading(false)
    }
  }, [statusFilter])

  useEffect(() => {
    void load()
  }, [load])

  const handleRetry = async (runId: string) => {
    setRetryingId(runId)
    setError(null)
    try {
      const updated = await api.retryRun(runId)
      setRuns((prev) => prev.map((r) => (r.id === runId ? updated : r)))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Retry failed')
    } finally {
      setRetryingId(null)
    }
  }

  const handleVisibility = async (run: AnalysisRun) => {
    setError(null)
    try {
      const updated = await api.toggleRunVisibility(run.id, !run.visible_to_customer)
      setRuns((prev) => prev.map((r) => (r.id === run.id ? updated : r)))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to toggle visibility')
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">Audit Log &amp; Runs</h1>
          <p className="mt-0.5 text-sm text-slate-400">
            Immutable snapshots of every LangGraph execution, payload, and customer visibility state.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 outline-none focus:border-cyan-500"
          >
            <option value="all">All Statuses</option>
            <option value="completed">Completed</option>
            <option value="processing">Processing</option>
            <option value="queued">Queued</option>
            <option value="failed">Failed</option>
          </select>
          <button
            type="button"
            onClick={() => void load()}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:border-cyan-500/50"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {loading ? (
        <LoadingScreen label="Loading immutable audit snapshots..." />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-800 bg-[#0F1623]">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-800 bg-[#0B1120] text-[11px] uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-5 py-3">Client</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Mode</th>
                  <th className="px-4 py-3">Health</th>
                  <th className="px-4 py-3">Exposure</th>
                  <th className="px-4 py-3">Created</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80">
                {runs.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-800/40">
                    <td className="px-5 py-3.5">
                      <Link
                        to={`/admin/clients/${r.client_id}`}
                        className="font-semibold text-slate-100 hover:text-cyan-300"
                      >
                        {r.client_name}
                      </Link>
                      <p className="font-mono text-[10px] text-slate-500">{r.session_namespace}</p>
                    </td>
                    <td className="px-4 py-3.5">
                      <RunStatusPill status={r.status} />
                    </td>
                    <td className="px-4 py-3.5">
                      <ExecutionModeBadge mode={r.mode} />
                    </td>
                    <td className={`px-4 py-3.5 font-bold tabular-nums ${healthColor(r.status === 'completed' ? r.health_score : null)}`}>
                      {r.status === 'completed' ? r.health_score : '—'}
                    </td>
                    <td className="px-4 py-3.5 text-rose-300 tabular-nums">
                      {r.status === 'completed' ? formatLakhs(r.revenue_at_risk_lakhs) : '—'}
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-400">{formatDateTime(r.created_at)}</td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center justify-end gap-1.5">
                        {r.status === 'completed' && (
                          <button
                            type="button"
                            onClick={() => void handleVisibility(r)}
                            title={r.visible_to_customer ? 'Hide from client' : 'Share with client'}
                            className={`rounded-lg border p-1.5 text-xs ${
                              r.visible_to_customer
                                ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                                : 'border-slate-700 text-slate-400 hover:text-slate-200'
                            }`}
                          >
                            {r.visible_to_customer ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
                          </button>
                        )}
                        {(r.status === 'failed' || r.status === 'queued') && (
                          <button
                            type="button"
                            disabled={retryingId === r.id}
                            onClick={() => void handleRetry(r.id)}
                            className="inline-flex items-center gap-1 rounded-lg border border-amber-500/40 bg-amber-500/10 px-2.5 py-1 text-xs font-medium text-amber-200 hover:bg-amber-500/20 disabled:opacity-60"
                          >
                            {retryingId === r.id ? (
                              <Loader2 className="h-3 w-3 animate-spin" />
                            ) : (
                              <RotateCcw className="h-3 w-3" />
                            )}
                            Retry
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => setInspectRun(r)}
                          className="rounded-lg border border-slate-700 px-2.5 py-1 text-xs font-medium text-cyan-300 hover:border-cyan-500/50"
                        >
                          Trace
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <Modal
        open={Boolean(inspectRun)}
        title={`Run Trace — ${inspectRun?.client_name || ''}`}
        subtitle={inspectRun?.session_namespace}
        onClose={() => setInspectRun(null)}
        maxWidth="max-w-3xl"
      >
        {inspectRun && (
          <div className="space-y-4">
            {inspectRun.error_message && <ErrorBanner message={inspectRun.error_message} />}
            <div>
              <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                Execution Trace
              </h4>
              <div className="space-y-2 rounded-xl border border-slate-800 bg-[#080C14] p-4">
                {inspectRun.execution_trace.map((evt, i) => (
                  <div key={i} className="flex flex-wrap items-start justify-between gap-3 text-xs">
                    <div className="min-w-0 flex-1">
                      <span className="font-semibold text-slate-200">{evt.label}: </span>
                      <span className="text-slate-400">{evt.detail}</span>
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5">
                      {evt.execution_mode && <ExecutionModeBadge mode={evt.execution_mode} />}
                      <RunStatusPill status={evt.status} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                Scoped Payload Snapshot
              </h4>
              <pre className="max-h-72 overflow-auto rounded-xl border border-slate-800 bg-slate-950 p-3 font-mono text-[11px] text-cyan-200">
                {JSON.stringify(inspectRun.payload_sent, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
