import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  CheckCircle2,
  Code2,
  Eye,
  EyeOff,
  Loader2,
  Play,
  ShieldCheck,
  SlidersHorizontal,
} from 'lucide-react'
import { api } from '../../lib/api'
import {
  ALL_AGENTS,
  ALL_DOMAINS,
  EMPTY_SIGNALS,
  type AdminClientDetail,
  type AgentInfo,
  type AnalysisRun,
  type ExecutionTraceEvent,
  type OperationalSignalsSubmit,
  type RecommendationStatus,
} from '../../types'
import { RunResultsPanel } from '../../components/RunResultsPanel'
import { SignalsForm } from '../../components/SignalsForm'
import {
  EmptyState,
  ErrorBanner,
  ExecutionModeBadge,
  LoadingScreen,
  Modal,
  RunStatusPill,
} from '../../components/ui'

export function ClientDetailPage() {
  const { clientId = '' } = useParams()

  const [detail, setDetail] = useState<AdminClientDetail | null>(null)
  const [registryAgents, setRegistryAgents] = useState<AgentInfo[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [selectedDomains, setSelectedDomains] = useState<string[]>(ALL_DOMAINS.map((d) => d.id))
  const [selectedAgents, setSelectedAgents] = useState<string[]>(ALL_AGENTS.map((a) => a.slug))
  const [includeProfile, setIncludeProfile] = useState(true)
  const [visibleToCustomer, setVisibleToCustomer] = useState(false)
  const [customInstruction, setCustomInstruction] = useState('')

  const [previewPayload, setPreviewPayload] = useState<Record<string, unknown> | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)

  const [streaming, setStreaming] = useState(false)
  const [liveSteps, setLiveSteps] = useState<ExecutionTraceEvent[]>([])
  const [activeRun, setActiveRun] = useState<AnalysisRun | null>(null)

  const [signalsOpen, setSignalsOpen] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [d, agentsList] = await Promise.all([api.clientDetail(clientId), api.listAgents()])
      setDetail(d)
      setRegistryAgents(agentsList)
      setActiveRun(d.latest_completed_run)
      const activeSlugs = agentsList.filter((a) => a.is_active).map((a) => a.slug)
      setSelectedAgents((prev) => prev.filter((slug) => activeSlugs.includes(slug)))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load client workspace')
    } finally {
      setLoading(false)
    }
  }, [clientId])

  useEffect(() => {
    void load()
  }, [load])

  const toggleItem = (list: string[], value: string, setter: (next: string[]) => void) => {
    setter(list.includes(value) ? list.filter((x) => x !== value) : [...list, value])
  }

  const handlePreviewPayload = async () => {
    setPreviewLoading(true)
    setError(null)
    try {
      const data = await api.previewPayload(clientId, {
        selected_domains: selectedDomains,
        selected_agents: selectedAgents,
        include_company_profile: includeProfile,
        custom_instruction: customInstruction || undefined,
      })
      setPreviewPayload(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to preview payload')
    } finally {
      setPreviewLoading(false)
    }
  }

  const handleDispatchStream = async () => {
    setStreaming(true)
    setLiveSteps([])
    setError(null)
    try {
      await api.dispatchRunStream(
        {
          client_id: clientId,
          selected_domains: selectedDomains,
          selected_agents: selectedAgents,
          include_company_profile: includeProfile,
          custom_instruction: customInstruction || undefined,
          visible_to_customer: visibleToCustomer,
        },
        {
          onStep: (step) => {
            setLiveSteps((prev) => [...prev, step])
          },
          onComplete: (run) => {
            setActiveRun(run)
            void load()
          },
          onError: (msg) => {
            setError(msg)
          },
        },
      )
    } finally {
      setStreaming(false)
    }
  }

  const handleToggleVisibility = async () => {
    if (!activeRun) return
    try {
      const updated = await api.toggleRunVisibility(activeRun.id, !activeRun.visible_to_customer)
      setActiveRun(updated)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update visibility')
    }
  }

  const handleUpdateRec = async (recId: string, status: RecommendationStatus) => {
    try {
      const updated = await api.updateRecommendationStatus(recId, status)
      setActiveRun((prev) =>
        prev
          ? { ...prev, recommendations: prev.recommendations.map((r) => (r.id === recId ? updated : r)) }
          : prev,
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update recommendation')
    }
  }

  const handleSaveSignals = async (payload: OperationalSignalsSubmit) => {
    setError(null)
    try {
      await api.updateClientSignals(clientId, payload)
      setSignalsOpen(false)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update signals')
    }
  }

  if (loading) return <LoadingScreen label="Loading client workspace..." />
  if (!detail) return <ErrorBanner message={error || 'Client not found'} />

  const { client, latest_signal } = detail
  const initialSignals: OperationalSignalsSubmit = latest_signal
    ? {
        supplier_data: latest_signal.supplier_data,
        inventory_data: latest_signal.inventory_data,
        sales_data: latest_signal.sales_data,
        finance_data: latest_signal.finance_data,
        customer_signal_data: latest_signal.customer_signal_data,
        weekly_revenue_series: latest_signal.weekly_revenue_series,
        consent_accepted: Boolean(client.consent_accepted_at),
      }
    : EMPTY_SIGNALS

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <Link
            to="/admin/clients"
            className="mb-2 inline-flex items-center gap-1 text-xs font-medium text-slate-400 hover:text-cyan-300"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Clients
          </Link>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-slate-50">{client.company_name}</h1>
            <RunStatusPill status={client.latest_run_status} />
            {client.review_requested && (
              <span className="rounded-full border border-amber-500/40 bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-amber-300">
                Review Requested
              </span>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-400">
            {client.contact_name} · {client.email} · {client.industry} · {client.city}, {client.state} ·
            Signal v{client.latest_signal_version} ({client.completeness_score}% complete)
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setSignalsOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-medium text-slate-200 hover:border-cyan-500/50"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            Edit Signals
          </button>
          {activeRun && (
            <button
              type="button"
              onClick={() => void handleToggleVisibility()}
              className={`inline-flex items-center gap-1.5 rounded-xl border px-3.5 py-2 text-xs font-medium transition ${
                activeRun.visible_to_customer
                  ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                  : 'border-slate-700 bg-slate-900 text-slate-300 hover:border-emerald-500/40'
              }`}
            >
              {activeRun.visible_to_customer ? (
                <>
                  <Eye className="h-3.5 w-3.5" /> Shared with Client
                </>
              ) : (
                <>
                  <EyeOff className="h-3.5 w-3.5" /> Hidden from Client
                </>
              )}
            </button>
          )}
        </div>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {/* LangGraph Orchestration Console */}
      <div className="rounded-2xl border border-slate-800 bg-[#0F1623] p-5">
        <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-100">LangGraph Multi-Agent Dispatch Console</h2>
            <p className="text-xs text-slate-400">
              Scoped namespace:{' '}
              <span className="font-mono text-cyan-400">sentinex_client_{client.id}</span>
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => void handlePreviewPayload()}
              disabled={previewLoading}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-medium text-cyan-300 hover:border-cyan-500/50"
            >
              {previewLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Code2 className="h-3.5 w-3.5" />}
              Payload X-Ray
            </button>
            <button
              type="button"
              onClick={() => void handleDispatchStream()}
              disabled={streaming || selectedAgents.length === 0}
              className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-60"
            >
              {streaming ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
              {streaming ? 'Orchestrating...' : 'Run Live Analysis'}
            </button>
          </div>
        </div>

        <div className="grid gap-4 lg:grid-cols-2">
          <div className="space-y-2">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Signal Domains Included
            </p>
            <div className="flex flex-wrap gap-2">
              {ALL_DOMAINS.map((d) => {
                const active = selectedDomains.includes(d.id)
                return (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => toggleItem(selectedDomains, d.id, setSelectedDomains)}
                    className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                      active
                        ? 'border-cyan-500/50 bg-cyan-500/15 text-cyan-200'
                        : 'border-slate-700 bg-slate-900 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {d.label}
                  </button>
                )
              })}
            </div>
          </div>

          <div className="space-y-2">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              LangGraph Agents Active
            </p>
            <div className="flex flex-wrap gap-2">
              {ALL_AGENTS.map((a) => {
                const reg = registryAgents.find((x) => x.slug === a.slug)
                const disabledInRegistry = reg ? !reg.is_active : false
                const active = selectedAgents.includes(a.slug) && !disabledInRegistry
                return (
                  <button
                    key={a.slug}
                    type="button"
                    disabled={disabledInRegistry}
                    title={disabledInRegistry ? 'Paused in AI Agents registry' : undefined}
                    onClick={() => toggleItem(selectedAgents, a.slug, setSelectedAgents)}
                    className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                      disabledInRegistry
                        ? 'cursor-not-allowed border-slate-800 bg-slate-900/40 text-slate-500 line-through'
                        : active
                          ? 'border-emerald-500/50 bg-emerald-500/15 text-emerald-200'
                          : 'border-slate-700 bg-slate-900 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {a.label}
                  </button>
                )
              })}
            </div>
          </div>
        </div>

        <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center">
          <input
            value={customInstruction}
            onChange={(e) => setCustomInstruction(e.target.value)}
            placeholder="Optional custom orchestrator instruction (e.g. 'Prioritize cold-chain spoilage mitigation')..."
            className="flex-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100 outline-none focus:border-cyan-500"
          />
          <label className="inline-flex shrink-0 items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={includeProfile}
              onChange={(e) => setIncludeProfile(e.target.checked)}
              className="h-3.5 w-3.5 accent-cyan-500"
            />
            Company context
          </label>
          <label className="inline-flex shrink-0 items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={visibleToCustomer}
              onChange={(e) => setVisibleToCustomer(e.target.checked)}
              className="h-3.5 w-3.5 accent-emerald-500"
            />
            Auto-share briefing
          </label>
        </div>

        {/* Live Execution Trace */}
        {liveSteps.length > 0 && (
          <div className="mt-4 space-y-2 rounded-xl border border-slate-800 bg-[#080C14] p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-cyan-400">
              Live Execution Trace
            </p>
            <div className="space-y-1.5">
              {liveSteps.map((step, i) => (
                <div key={`${step.node}-${i}`} className="flex flex-wrap items-start gap-2 text-xs">
                  <CheckCircle2
                    className={`mt-0.5 h-3.5 w-3.5 shrink-0 ${
                      step.status === 'skipped' ? 'text-slate-500' : 'text-emerald-400'
                    }`}
                  />
                  <span className="font-semibold text-slate-200">{step.label}</span>
                  {step.execution_mode && <ExecutionModeBadge mode={step.execution_mode} />}
                  <span className="text-slate-400">{step.detail}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Payload X-Ray */}
        {previewPayload && (
          <div className="mt-4 rounded-xl border border-cyan-500/30 bg-[#080C14] p-4">
            <div className="mb-2 flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs font-semibold text-emerald-300">
                <ShieldCheck className="h-4 w-4" />
                Payload X-Ray · PII Sanitized Allow-List Verified
              </div>
              <button
                type="button"
                onClick={() => setPreviewPayload(null)}
                className="text-xs text-slate-400 hover:text-slate-200"
              >
                Close
              </button>
            </div>
            <pre className="max-h-72 overflow-auto rounded-lg bg-slate-950 p-3 font-mono text-[11px] leading-relaxed text-cyan-200">
              {JSON.stringify(previewPayload, null, 2)}
            </pre>
          </div>
        )}
      </div>

      {/* Latest Run Results */}
      {activeRun ? (
        <RunResultsPanel
          run={activeRun}
          weeklySeries={latest_signal?.weekly_revenue_series}
          onUpdateRecStatus={handleUpdateRec}
        />
      ) : (
        <EmptyState
          icon={<Play className="h-6 w-6" />}
          title="No completed analysis run yet"
          description="Use the LangGraph Dispatch Console above to trigger the first multi-agent risk scan for this client."
        />
      )}

      <Modal
        open={signalsOpen}
        title={`Edit Signals — ${client.company_name}`}
        subtitle="Saves a new versioned snapshot across all 5 operational risk domains."
        onClose={() => setSignalsOpen(false)}
        maxWidth="max-w-4xl"
      >
        <SignalsForm
          key={latest_signal?.id || 'new'}
          initial={initialSignals}
          onSubmit={handleSaveSignals}
          submitLabel="Save New Snapshot Version"
          showConsent={false}
        />
      </Modal>
    </div>
  )
}
