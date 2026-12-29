export type UserRole = 'admin' | 'customer'

export interface User {
  id: string
  email: string
  role: UserRole
  full_name: string
  client_id: string | null
  company_name: string | null
  created_at: string
}

export interface SupplierSignalData {
  vendor_count: number
  avg_lead_time_days: number
  lead_time_drift_days: number
  on_time_delivery_pct: number
  notes: string
}

export interface InventorySignalData {
  stock_cover_days: number
  low_stock_skus: number
  total_active_skus: number
  notes: string
}

export interface SalesSignalData {
  weekly_actual_revenue_inr: number
  weekly_baseline_revenue_inr: number
  order_change_pct: number
  unfulfilled_orders: number
  notes: string
}

export interface FinanceSignalData {
  receivables_overdue_inr: number
  collection_lag_days: number
  cash_gap_inr: number
  notes: string
}

export interface CustomerSignalData {
  csat_score: number
  open_tickets: number
  churn_risk_pct: number
  ltv_at_risk_inr: number
  notes: string
}

export interface WeeklyRevenuePoint {
  week: string
  actual_lakhs: number
  baseline_lakhs: number
}

export interface OperationalSignalsSubmit {
  supplier_data: SupplierSignalData
  inventory_data: InventorySignalData
  sales_data: SalesSignalData
  finance_data: FinanceSignalData
  customer_signal_data: CustomerSignalData
  weekly_revenue_series: WeeklyRevenuePoint[]
  consent_accepted: boolean
}

export interface OperationalSignalOut {
  id: string
  client_id: string
  version: number
  supplier_data: SupplierSignalData
  inventory_data: InventorySignalData
  sales_data: SalesSignalData
  finance_data: FinanceSignalData
  customer_signal_data: CustomerSignalData
  weekly_revenue_series: WeeklyRevenuePoint[]
  completeness_score: number
  created_at: string
}

export interface PortalProfile {
  id: string
  company_name: string
  contact_name: string
  phone: string
  email: string
  industry: string
  city: string
  state: string
  currency: string
  notes: string
  consent_accepted_at: string | null
  review_requested: boolean
  completeness_score: number
  latest_signal_version: number
  last_submitted_at: string | null
  latest_shared_health_score: number | null
  latest_shared_run_at: string | null
  updated_at: string
}

export interface AdminClientSummary {
  id: string
  user_id: string | null
  is_offline: boolean
  company_name: string
  contact_name: string
  phone: string
  email: string
  industry: string
  city: string
  state: string
  currency: string
  notes: string
  consent_accepted_at: string | null
  review_requested: boolean
  completeness_score: number
  latest_signal_version: number
  latest_health_score: number | null
  latest_health_delta: number | null
  latest_revenue_at_risk_lakhs: number | null
  latest_run_status: string | null
  latest_run_at: string | null
  high_risk_count: number
  active_risk_count: number
  created_at: string
  updated_at: string
}

export interface CascadeStep {
  step?: number
  node: string
  domain?: string
  metric?: string
  status?: string
}

export interface ExecutionTraceEvent {
  node: string
  label: string
  detail: string
  status: string
  execution_mode?: string
  timestamp: string
}

export interface RiskItem {
  id: string
  run_id: string
  client_id: string
  title: string
  domain: string
  department: string
  severity: 'HIGH' | 'MEDIUM' | 'LOW' | string
  probability_pct: number
  impact_amount_inr: number
  impact_summary: string
  forecast_horizon: string
  contributing_signals: string[]
  cascade_chain: CascadeStep[]
  created_at: string
}

export type RecommendationStatus = 'open' | 'in_progress' | 'completed'

export interface Recommendation {
  id: string
  run_id: string
  risk_item_id: string | null
  client_id: string
  title: string
  rationale: string
  suggested_action: string
  owner_role: string
  priority: 'HIGH' | 'MEDIUM' | 'LOW' | string
  estimated_protected_inr: number
  status: RecommendationStatus
  created_at: string
  updated_at: string
}

export interface AnalysisRun {
  id: string
  client_id: string
  client_name: string
  signal_snapshot_id: string | null
  triggered_by: string | null
  selected_agents: string[]
  session_namespace: string
  payload_sent: Record<string, unknown>
  custom_instruction: string | null
  mode: string
  status: 'queued' | 'processing' | 'completed' | 'failed' | string
  execution_trace: ExecutionTraceEvent[]
  health_score: number
  health_delta: number
  revenue_at_risk_lakhs: number
  exposure_window_days: number
  agent_outputs: {
    executive_summary?: string
    correlated_chains?: Array<CascadeStep[] | { chain?: CascadeStep[]; summary?: string; [k: string]: unknown }>
    execution_modes?: Record<string, string>
    inactive_agents_filtered?: string[]
    correlation_meta?: {
      confidence_pct?: number
      lag_days?: number
      pearson_r?: number | null
      propagation_links?: number
      active_domains?: number
      simulated?: boolean
      fallback_reason?: string
    }
    [k: string]: unknown
  }
  error_message: string | null
  visible_to_customer: boolean
  created_at: string
  completed_at: string | null
  risk_items: RiskItem[]
  recommendations: Recommendation[]
}

export interface AdminClientDetail {
  client: AdminClientSummary
  latest_signal: OperationalSignalOut | null
  signal_history: OperationalSignalOut[]
  latest_completed_run: AnalysisRun | null
}

export interface AgentInfo {
  id: string
  slug: string
  name: string
  domain: string
  description: string
  default_signal_domains: string[]
  mode: 'mock' | 'live' | string
  is_active: boolean
  run_count: number
}

export interface PortfolioSummary {
  total_clients: number
  avg_health_score: number
  total_revenue_at_risk_lakhs: number
  total_active_risks: number
  total_high_risks: number
  review_waiting_count: number
  total_recommendations: number
  completed_recommendations: number
  mode: string
  clients: AdminClientSummary[]
  domain_exposure: Array<{ department: string; exposure_lakhs: number }>
  severity_distribution: Array<{ severity: string; count: number }>
  drift_vs_cover: Array<{
    client: string
    lead_time_drift: number
    stock_cover: number
    health_score: number
  }>
}

export interface DispatchPayloadRequest {
  selected_domains: string[]
  selected_agents: string[]
  include_company_profile: boolean
  custom_instruction?: string
}

export interface DispatchRunRequest extends DispatchPayloadRequest {
  client_id: string
  visible_to_customer: boolean
}

export interface AdminClientCreate {
  company_name: string
  contact_name: string
  email: string
  phone: string
  industry: string
  city: string
  state: string
  currency: string
  notes: string
  consent_accepted: boolean
}

export const ALL_DOMAINS = [
  { id: 'supplier', label: 'Supplier' },
  { id: 'inventory', label: 'Inventory' },
  { id: 'sales', label: 'Sales' },
  { id: 'finance', label: 'Finance' },
  { id: 'customer_signals', label: 'Customer Signals' },
] as const

export const ALL_AGENTS = [
  { slug: 'supplier_agent', label: 'Supplier Agent' },
  { slug: 'inventory_agent', label: 'Inventory Agent' },
  { slug: 'sales_agent', label: 'Sales Agent' },
  { slug: 'finance_agent', label: 'Finance Agent' },
  { slug: 'customer_agent', label: 'Customer Agent' },
  { slug: 'risk_orchestrator', label: 'Risk Orchestrator' },
] as const

export const EMPTY_SIGNALS: OperationalSignalsSubmit = {
  supplier_data: {
    vendor_count: 10,
    avg_lead_time_days: 7,
    lead_time_drift_days: 2,
    on_time_delivery_pct: 90,
    notes: '',
  },
  inventory_data: {
    stock_cover_days: 10,
    low_stock_skus: 5,
    total_active_skus: 100,
    notes: '',
  },
  sales_data: {
    weekly_actual_revenue_inr: 600000,
    weekly_baseline_revenue_inr: 650000,
    order_change_pct: -5,
    unfulfilled_orders: 8,
    notes: '',
  },
  finance_data: {
    receivables_overdue_inr: 80000,
    collection_lag_days: 10,
    cash_gap_inr: 30000,
    notes: '',
  },
  customer_signal_data: {
    csat_score: 82,
    open_tickets: 6,
    churn_risk_pct: 6,
    ltv_at_risk_inr: 25000,
    notes: '',
  },
  weekly_revenue_series: [
    { week: 'W1', actual_lakhs: 6.4, baseline_lakhs: 6.5 },
    { week: 'W2', actual_lakhs: 6.3, baseline_lakhs: 6.5 },
    { week: 'W3', actual_lakhs: 6.1, baseline_lakhs: 6.5 },
    { week: 'W4', actual_lakhs: 6.0, baseline_lakhs: 6.5 },
  ],
  consent_accepted: false,
}
