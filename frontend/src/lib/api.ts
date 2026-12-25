import type {
  AdminClientCreate,
  AdminClientDetail,
  AdminClientSummary,
  AgentInfo,
  AnalysisRun,
  DispatchPayloadRequest,
  DispatchRunRequest,
  ExecutionTraceEvent,
  OperationalSignalOut,
  OperationalSignalsSubmit,
  PortfolioSummary,
  PortalProfile,
  Recommendation,
  RecommendationStatus,
  User,
} from '../types'

const API_BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') || ''

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    credentials: 'include',
  })

  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const data = await res.json()
      if (typeof data?.detail === 'string') {
        message = data.detail
      } else if (Array.isArray(data?.detail)) {
        message = data.detail.map((d: { msg?: string }) => d.msg || 'Validation error').join(', ')
      }
    } catch {
      // ignore non-JSON errors
    }
    throw new ApiError(message, res.status)
  }

  if (res.status === 204) {
    return undefined as T
  }
  return (await res.json()) as T
}

export const api = {
  // Auth
  login(body: { email: string; password: string; expected_portal?: 'admin' | 'customer' }) {
    return request<User>('/api/auth/login', { method: 'POST', body: JSON.stringify(body) })
  },
  signup(body: {
    email: string
    password: string
    full_name: string
    company_name: string
    industry?: string
    city?: string
    state?: string
    phone?: string
  }) {
    return request<User>('/api/auth/signup', { method: 'POST', body: JSON.stringify(body) })
  },
  logout() {
    return request<{ ok: boolean }>('/api/auth/logout', { method: 'POST' })
  },
  me() {
    return request<User>('/api/auth/me')
  },
  health() {
    return request<{ status: string; app: string; version: string; agent_mode: string; database: string }>(
      '/api/health',
    )
  },

  // Customer Portal
  portalProfile() {
    return request<PortalProfile>('/api/portal/profile')
  },
  updatePortalProfile(body: Partial<PortalProfile> & { consent_accepted?: boolean }) {
    return request<PortalProfile>('/api/portal/profile', {
      method: 'PUT',
      body: JSON.stringify(body),
    })
  },
  portalSignals() {
    return request<OperationalSignalOut | null>('/api/portal/signals')
  },
  submitPortalSignals(body: OperationalSignalsSubmit) {
    return request<OperationalSignalOut>('/api/portal/signals', {
      method: 'POST',
      body: JSON.stringify(body),
    })
  },
  portalBriefings() {
    return request<AnalysisRun[]>('/api/portal/briefings')
  },
  requestRiskReview() {
    return request<{ ok: boolean; review_requested: boolean }>('/api/portal/request-review', {
      method: 'POST',
    })
  },

  // Admin Command Center
  portfolio() {
    return request<PortfolioSummary>('/api/admin/portfolio')
  },
  listClients(params: { search?: string; industry?: string; consent?: string; review_only?: boolean } = {}) {
    const qs = new URLSearchParams()
    if (params.search) qs.set('search', params.search)
    if (params.industry && params.industry !== 'all') qs.set('industry', params.industry)
    if (params.consent && params.consent !== 'all') qs.set('consent', params.consent)
    if (params.review_only) qs.set('review_only', 'true')
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return request<AdminClientSummary[]>(`/api/admin/clients${suffix}`)
  },
  clientDetail(clientId: string) {
    return request<AdminClientDetail>(`/api/admin/clients/${clientId}`)
  },
  createClient(body: AdminClientCreate) {
    return request<AdminClientSummary>('/api/admin/clients', {
      method: 'POST',
      body: JSON.stringify(body),
    })
  },
  updateClient(clientId: string, body: Partial<AdminClientCreate>) {
    return request<AdminClientSummary>(`/api/admin/clients/${clientId}`, {
      method: 'PUT',
      body: JSON.stringify(body),
    })
  },
  updateClientSignals(clientId: string, body: OperationalSignalsSubmit) {
    return request<OperationalSignalOut>(`/api/admin/clients/${clientId}/signals`, {
      method: 'PUT',
      body: JSON.stringify(body),
    })
  },
  previewPayload(clientId: string, body: DispatchPayloadRequest) {
    return request<Record<string, unknown>>(`/api/admin/clients/${clientId}/payload-preview`, {
      method: 'POST',
      body: JSON.stringify(body),
    })
  },
  listAgents() {
    return request<AgentInfo[]>('/api/admin/agents')
  },
  updateAgent(agentId: string, body: { is_active?: boolean; mode?: 'mock' | 'live' }) {
    return request<AgentInfo>(`/api/admin/agents/${agentId}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    })
  },
  listRuns(params: { client_id?: string; status?: string } = {}) {
    const qs = new URLSearchParams()
    if (params.client_id) qs.set('client_id', params.client_id)
    if (params.status && params.status !== 'all') qs.set('status', params.status)
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return request<AnalysisRun[]>(`/api/admin/runs${suffix}`)
  },
  dispatchRun(body: DispatchRunRequest) {
    return request<AnalysisRun>('/api/admin/runs/dispatch', {
      method: 'POST',
      body: JSON.stringify(body),
    })
  },
  async dispatchRunStream(
    body: DispatchRunRequest,
    handlers: {
      onStep: (step: ExecutionTraceEvent, index: number, total: number) => void
      onComplete: (run: AnalysisRun) => void
      onError: (detail: string) => void
    },
  ) {
    const res = await fetch(`${API_BASE}/api/admin/runs/dispatch-stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify(body),
    })
    if (!res.ok || !res.body) {
      handlers.onError(`Stream failed with HTTP ${res.status}`)
      return
    }
    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const chunks = buffer.split('\n\n')
      buffer = chunks.pop() || ''
      for (const chunk of chunks) {
        const line = chunk.trim()
        if (!line.startsWith('data:')) continue
        const jsonStr = line.slice(5).trim()
        if (!jsonStr) continue
        try {
          const evt = JSON.parse(jsonStr) as {
            type: 'step' | 'complete' | 'error'
            step?: ExecutionTraceEvent
            index?: number
            total?: number
            run?: AnalysisRun
            detail?: string
          }
          if (evt.type === 'step' && evt.step) {
            handlers.onStep(evt.step, evt.index ?? 0, evt.total ?? 1)
          } else if (evt.type === 'complete' && evt.run) {
            handlers.onComplete(evt.run)
          } else if (evt.type === 'error') {
            handlers.onError(evt.detail || 'Orchestration error')
          }
        } catch {
          // ignore malformed SSE packet
        }
      }
    }
  },
  bulkDispatch(body: {
    client_ids: string[]
    selected_domains: string[]
    selected_agents: string[]
    custom_instruction?: string
  }) {
    return request<AnalysisRun[]>('/api/admin/runs/bulk-dispatch', {
      method: 'POST',
      body: JSON.stringify(body),
    })
  },
  retryRun(runId: string) {
    return request<AnalysisRun>(`/api/admin/runs/${runId}/retry`, { method: 'POST' })
  },
  toggleRunVisibility(runId: string, visible: boolean) {
    return request<AnalysisRun>(`/api/admin/runs/${runId}/visibility`, {
      method: 'PATCH',
      body: JSON.stringify({ visible_to_customer: visible }),
    })
  },
  updateRecommendationStatus(recId: string, status: RecommendationStatus) {
    return request<Recommendation>(`/api/admin/recommendations/${recId}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    })
  },
  exportCsvUrl(ids?: string[]) {
    const qs = ids && ids.length > 0 ? `?ids=${encodeURIComponent(ids.join(','))}` : ''
    return `${API_BASE}/api/admin/export/csv${qs}`
  },
}
