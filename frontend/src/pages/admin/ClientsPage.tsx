import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowUpRight,
  Download,
  Loader2,
  Play,
  Plus,
  Search,
} from 'lucide-react'
import { api } from '../../lib/api'
import { formatLakhs, healthColor } from '../../lib/format'
import { ALL_AGENTS, ALL_DOMAINS, type AdminClientCreate, type AdminClientSummary } from '../../types'
import { ErrorBanner, LoadingScreen, Modal, RunStatusPill } from '../../components/ui'

const EMPTY_CLIENT: AdminClientCreate = {
  company_name: '',
  contact_name: '',
  email: '',
  phone: '',
  industry: 'Wholesale Supply',
  city: '',
  state: '',
  currency: 'INR',
  notes: '',
  consent_accepted: true,
}

export function ClientsPage() {
  const [clients, setClients] = useState<AdminClientSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const [search, setSearch] = useState('')
  const [consent, setConsent] = useState('all')
  const [reviewOnly, setReviewOnly] = useState(false)
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [bulkBusy, setBulkBusy] = useState(false)

  const [createOpen, setCreateOpen] = useState(false)
  const [createForm, setCreateForm] = useState<AdminClientCreate>(EMPTY_CLIENT)
  const [creating, setCreating] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const list = await api.listClients({ search, consent, review_only: reviewOnly })
      setClients(list)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load clients')
    } finally {
      setLoading(false)
    }
  }, [search, consent, reviewOnly])

  useEffect(() => {
    const t = window.setTimeout(() => void load(), 180)
    return () => window.clearTimeout(t)
  }, [load])

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]))
  }

  const handleBulkDispatch = async () => {
    if (selectedIds.length === 0) return
    setBulkBusy(true)
    setError(null)
    try {
      const runs = await api.bulkDispatch({
        client_ids: selectedIds,
        selected_domains: ALL_DOMAINS.map((d) => d.id),
        selected_agents: ALL_AGENTS.map((a) => a.slug),
      })
      setNotice(`Dispatched ${runs.length} LangGraph analysis run(s).`)
      setSelectedIds([])
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Bulk dispatch failed')
    } finally {
      setBulkBusy(false)
    }
  }

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault()
    setCreating(true)
    setError(null)
    try {
      const created = await api.createClient(createForm)
      setCreateOpen(false)
      setCreateForm(EMPTY_CLIENT)
      setNotice(`Added offline client "${created.company_name}".`)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create client')
    } finally {
      setCreating(false)
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">Client Accounts</h1>
          <p className="mt-0.5 text-sm text-slate-400">
            Manage portal-linked &amp; offline SME accounts, consent status, and bulk orchestration.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <a
            href={api.exportCsvUrl(selectedIds)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-medium text-slate-200 hover:border-cyan-500/50"
          >
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </a>
          <button
            type="button"
            onClick={() => setCreateOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400"
          >
            <Plus className="h-3.5 w-3.5" />
            Add Offline Client
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-col gap-3 rounded-2xl border border-slate-800 bg-[#0F1623] p-4 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search company, contact, email, or city..."
            className="w-full rounded-lg border border-slate-700 bg-slate-900 py-2 pr-3 pl-9 text-sm text-slate-100 outline-none focus:border-cyan-500"
          />
        </div>
        <select
          value={consent}
          onChange={(e) => setConsent(e.target.value)}
          className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 outline-none focus:border-cyan-500"
        >
          <option value="all">All Consent</option>
          <option value="accepted">Consent Accepted</option>
          <option value="pending">Consent Pending</option>
        </select>
        <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-300">
          <input
            type="checkbox"
            checked={reviewOnly}
            onChange={(e) => setReviewOnly(e.target.checked)}
            className="h-4 w-4 accent-amber-500"
          />
          Review requested
        </label>
        {selectedIds.length > 0 && (
          <button
            type="button"
            disabled={bulkBusy}
            onClick={() => void handleBulkDispatch()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-amber-500 px-3.5 py-2 text-xs font-semibold text-slate-950 hover:bg-amber-400 disabled:opacity-60"
          >
            {bulkBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
            Run {selectedIds.length} Selected
          </button>
        )}
      </div>

      {notice && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-200">
          {notice}
        </div>
      )}
      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {loading ? (
        <LoadingScreen label="Loading client directory..." />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-800 bg-[#0F1623]">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-800 bg-[#0B1120] text-[11px] uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="w-10 px-4 py-3">
                    <input
                      type="checkbox"
                      checked={clients.length > 0 && selectedIds.length === clients.length}
                      onChange={(e) => setSelectedIds(e.target.checked ? clients.map((c) => c.id) : [])}
                      className="h-4 w-4 accent-cyan-500"
                    />
                  </th>
                  <th className="px-4 py-3">Company</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Completeness</th>
                  <th className="px-4 py-3">Health</th>
                  <th className="px-4 py-3">Exposure</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Workspace</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80">
                {clients.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-800/40">
                    <td className="px-4 py-3.5">
                      <input
                        type="checkbox"
                        checked={selectedIds.includes(c.id)}
                        onChange={() => toggleSelect(c.id)}
                        className="h-4 w-4 accent-cyan-500"
                      />
                    </td>
                    <td className="px-4 py-3.5">
                      <Link
                        to={`/admin/clients/${c.id}`}
                        className="font-semibold text-slate-100 hover:text-cyan-300"
                      >
                        {c.company_name}
                      </Link>
                      <p className="text-xs text-slate-400">
                        {c.contact_name} · {c.email}
                      </p>
                    </td>
                    <td className="px-4 py-3.5 text-xs">
                      <span
                        className={`rounded-full border px-2 py-0.5 ${
                          c.is_offline
                            ? 'border-slate-600 bg-slate-800 text-slate-300'
                            : 'border-cyan-500/35 bg-cyan-500/10 text-cyan-300'
                        }`}
                      >
                        {c.is_offline ? 'Offline' : 'Portal'}
                      </span>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2">
                        <div className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-800">
                          <div
                            className="h-full rounded-full bg-cyan-500"
                            style={{ width: `${c.completeness_score}%` }}
                          />
                        </div>
                        <span className="text-xs text-slate-300 tabular-nums">{c.completeness_score}%</span>
                      </div>
                    </td>
                    <td className={`px-4 py-3.5 font-bold tabular-nums ${healthColor(c.latest_health_score)}`}>
                      {c.latest_health_score ?? '—'}
                    </td>
                    <td className="px-4 py-3.5 text-rose-300 tabular-nums">
                      {formatLakhs(c.latest_revenue_at_risk_lakhs)}
                    </td>
                    <td className="px-4 py-3.5">
                      <RunStatusPill status={c.latest_run_status} />
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <Link
                        to={`/admin/clients/${c.id}`}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs font-medium text-cyan-300 hover:border-cyan-500/50 hover:bg-cyan-500/10"
                      >
                        Inspect <ArrowUpRight className="h-3.5 w-3.5" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <Modal
        open={createOpen}
        title="Add Offline Client Account"
        subtitle="Creates an owner-managed SME account without requiring portal signup."
        onClose={() => setCreateOpen(false)}
      >
        <form onSubmit={(e) => void handleCreate(e)} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-300">Company Name</span>
              <input
                required
                value={createForm.company_name}
                onChange={(e) => setCreateForm({ ...createForm, company_name: e.target.value })}
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
              />
            </label>
            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-300">Contact Name</span>
              <input
                required
                value={createForm.contact_name}
                onChange={(e) => setCreateForm({ ...createForm, contact_name: e.target.value })}
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
              />
            </label>
            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-300">Email</span>
              <input
                type="email"
                required
                value={createForm.email}
                onChange={(e) => setCreateForm({ ...createForm, email: e.target.value })}
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
              />
            </label>
            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-300">Phone</span>
              <input
                value={createForm.phone}
                onChange={(e) => setCreateForm({ ...createForm, phone: e.target.value })}
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
              />
            </label>
            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-300">Industry</span>
              <input
                value={createForm.industry}
                onChange={(e) => setCreateForm({ ...createForm, industry: e.target.value })}
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
              />
            </label>
            <div className="grid grid-cols-2 gap-2">
              <label className="block space-y-1">
                <span className="text-xs font-medium text-slate-300">City</span>
                <input
                  value={createForm.city}
                  onChange={(e) => setCreateForm({ ...createForm, city: e.target.value })}
                  className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                />
              </label>
              <label className="block space-y-1">
                <span className="text-xs font-medium text-slate-300">State</span>
                <input
                  value={createForm.state}
                  onChange={(e) => setCreateForm({ ...createForm, state: e.target.value })}
                  className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
                />
              </label>
            </div>
            <label className="block space-y-1 sm:col-span-2">
              <span className="text-xs font-medium text-slate-300">Intake Notes</span>
              <textarea
                rows={2}
                value={createForm.notes}
                onChange={(e) => setCreateForm({ ...createForm, notes: e.target.value })}
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-500"
              />
            </label>
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={createForm.consent_accepted}
              onChange={(e) => setCreateForm({ ...createForm, consent_accepted: e.target.checked })}
              className="h-4 w-4 accent-cyan-500"
            />
            Client verbal/written consent recorded
          </label>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setCreateOpen(false)}
              className="rounded-lg border border-slate-700 px-4 py-2 text-xs font-medium text-slate-300"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={creating}
              className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-60"
            >
              {creating && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              Create Client
            </button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
