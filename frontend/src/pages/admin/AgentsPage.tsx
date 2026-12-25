import { useCallback, useEffect, useState } from 'react'
import { Bot, Power } from 'lucide-react'
import { api } from '../../lib/api'
import type { AgentInfo } from '../../types'
import { ErrorBanner, LoadingScreen } from '../../components/ui'

export function AgentsPage() {
  const [agents, setAgents] = useState<AgentInfo[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      setAgents(await api.listAgents())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load agents registry')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  const patchAgent = async (agent: AgentInfo, body: { is_active?: boolean; mode?: 'mock' | 'live' }) => {
    setError(null)
    try {
      const updated = await api.updateAgent(agent.id, body)
      setAgents((prev) => prev.map((a) => (a.id === agent.id ? updated : a)))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update agent')
    }
  }

  if (loading) return <LoadingScreen label="Loading LangGraph agent registry..." />

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-50">AI Agent Registry</h1>
        <p className="mt-0.5 text-sm text-slate-400">
          5 specialist domain agents + 1 cross-functional Risk Orchestrator.
        </p>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {agents.map((a) => (
          <div
            key={a.id}
            className="flex flex-col justify-between rounded-2xl border border-slate-800 bg-[#0F1623] p-5"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 p-2 text-cyan-400">
                    <Bot className="h-5 w-5" />
                  </div>
                  <div>
                    <h2 className="text-sm font-semibold text-slate-100">{a.name}</h2>
                    <p className="font-mono text-[11px] text-slate-400">{a.slug}</p>
                  </div>
                </div>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${
                    a.is_active
                      ? 'bg-emerald-500/15 text-emerald-300'
                      : 'bg-slate-800 text-slate-400'
                  }`}
                >
                  {a.is_active ? 'Active' : 'Paused'}
                </span>
              </div>

              <p className="mt-3 text-xs leading-relaxed text-slate-300">{a.description}</p>

              <div className="mt-3 flex flex-wrap gap-1.5">
                {a.default_signal_domains.map((d) => (
                  <span
                    key={d}
                    className="rounded-md border border-slate-700 bg-slate-900 px-2 py-0.5 font-mono text-[10px] text-slate-300"
                  >
                    {d}
                  </span>
                ))}
              </div>
            </div>

            <div className="mt-5 flex items-center justify-between border-t border-slate-800 pt-3.5">
              <div className="flex items-center gap-2">
                <select
                  value={a.mode}
                  onChange={(e) => void patchAgent(a, { mode: e.target.value as 'mock' | 'live' })}
                  className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs font-mono text-slate-200 outline-none focus:border-cyan-500"
                >
                  <option value="mock">mock</option>
                  <option value="live">live</option>
                </select>
                <span className="text-[11px] text-slate-500 tabular-nums">{a.run_count} runs</span>
              </div>
              <button
                type="button"
                onClick={() => void patchAgent(a, { is_active: !a.is_active })}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-xs font-medium text-slate-200 hover:border-cyan-500/50"
              >
                <Power className="h-3.5 w-3.5" />
                {a.is_active ? 'Disable' : 'Enable'}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
