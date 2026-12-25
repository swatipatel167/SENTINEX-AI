import { useState, type FormEvent } from 'react'
import { Loader2, Save } from 'lucide-react'
import type { OperationalSignalsSubmit } from '../types'

function NumberField({
  label,
  value,
  onChange,
  step = 'any',
  min = 0,
}: {
  label: string
  value: number
  onChange: (val: number) => void
  step?: string
  min?: number
}) {
  return (
    <label className="block space-y-1">
      <span className="text-xs font-medium text-slate-300">{label}</span>
      <input
        type="number"
        step={step}
        min={min}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full rounded-lg border border-slate-700 bg-slate-900/80 px-3 py-2 text-sm text-slate-100 tabular-nums outline-none transition focus:border-cyan-500"
      />
    </label>
  )
}

function NotesField({
  label = 'Operational Notes',
  value,
  onChange,
}: {
  label?: string
  value: string
  onChange: (val: string) => void
}) {
  return (
    <label className="block space-y-1 sm:col-span-2">
      <span className="text-xs font-medium text-slate-300">{label}</span>
      <input
        type="text"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Key anomalies, context, or seasonal drivers..."
        className="w-full rounded-lg border border-slate-700 bg-slate-900/80 px-3 py-2 text-sm text-slate-100 outline-none transition focus:border-cyan-500"
      />
    </label>
  )
}

export function SignalsForm({
  initial,
  onSubmit,
  submitLabel = 'Save Signal Snapshot',
  showConsent = true,
}: {
  initial: OperationalSignalsSubmit
  onSubmit: (payload: OperationalSignalsSubmit) => Promise<void>
  submitLabel?: string
  showConsent?: boolean
}) {
  const [form, setForm] = useState<OperationalSignalsSubmit>(initial)
  const [saving, setSaving] = useState(false)

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      await onSubmit(form)
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={(e) => void handleSubmit(e)} className="space-y-5">
      {/* 1. Supplier */}
      <section className="rounded-xl border border-slate-800 bg-[#0B1120]/70 p-4">
        <h4 className="mb-3 text-xs font-semibold uppercase tracking-wider text-cyan-400">
          1. Supplier Domain
        </h4>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <NumberField
            label="Active Vendors"
            value={form.supplier_data.vendor_count}
            step="1"
            onChange={(v) => setForm({ ...form, supplier_data: { ...form.supplier_data, vendor_count: v } })}
          />
          <NumberField
            label="Avg Lead Time (days)"
            value={form.supplier_data.avg_lead_time_days}
            onChange={(v) =>
              setForm({ ...form, supplier_data: { ...form.supplier_data, avg_lead_time_days: v } })
            }
          />
          <NumberField
            label="Lead-Time Drift (days)"
            value={form.supplier_data.lead_time_drift_days}
            onChange={(v) =>
              setForm({ ...form, supplier_data: { ...form.supplier_data, lead_time_drift_days: v } })
            }
          />
          <NumberField
            label="On-Time Delivery (%)"
            value={form.supplier_data.on_time_delivery_pct}
            onChange={(v) =>
              setForm({ ...form, supplier_data: { ...form.supplier_data, on_time_delivery_pct: v } })
            }
          />
          <NotesField
            value={form.supplier_data.notes}
            onChange={(v) => setForm({ ...form, supplier_data: { ...form.supplier_data, notes: v } })}
          />
        </div>
      </section>

      {/* 2. Inventory */}
      <section className="rounded-xl border border-slate-800 bg-[#0B1120]/70 p-4">
        <h4 className="mb-3 text-xs font-semibold uppercase tracking-wider text-cyan-400">
          2. Inventory Domain
        </h4>
        <div className="grid gap-3 sm:grid-cols-3">
          <NumberField
            label="Stock Cover (days)"
            value={form.inventory_data.stock_cover_days}
            onChange={(v) =>
              setForm({ ...form, inventory_data: { ...form.inventory_data, stock_cover_days: v } })
            }
          />
          <NumberField
            label="Low-Stock SKUs"
            value={form.inventory_data.low_stock_skus}
            step="1"
            onChange={(v) =>
              setForm({ ...form, inventory_data: { ...form.inventory_data, low_stock_skus: v } })
            }
          />
          <NumberField
            label="Total Active SKUs"
            value={form.inventory_data.total_active_skus}
            step="1"
            onChange={(v) =>
              setForm({ ...form, inventory_data: { ...form.inventory_data, total_active_skus: v } })
            }
          />
          <NotesField
            value={form.inventory_data.notes}
            onChange={(v) => setForm({ ...form, inventory_data: { ...form.inventory_data, notes: v } })}
          />
        </div>
      </section>

      {/* 3. Sales */}
      <section className="rounded-xl border border-slate-800 bg-[#0B1120]/70 p-4">
        <h4 className="mb-3 text-xs font-semibold uppercase tracking-wider text-cyan-400">
          3. Sales Domain
        </h4>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <NumberField
            label="Weekly Actual (₹)"
            value={form.sales_data.weekly_actual_revenue_inr}
            step="1000"
            onChange={(v) =>
              setForm({ ...form, sales_data: { ...form.sales_data, weekly_actual_revenue_inr: v } })
            }
          />
          <NumberField
            label="Weekly Baseline (₹)"
            value={form.sales_data.weekly_baseline_revenue_inr}
            step="1000"
            onChange={(v) =>
              setForm({ ...form, sales_data: { ...form.sales_data, weekly_baseline_revenue_inr: v } })
            }
          />
          <NumberField
            label="Order Change (%)"
            value={form.sales_data.order_change_pct}
            min={-100}
            onChange={(v) => setForm({ ...form, sales_data: { ...form.sales_data, order_change_pct: v } })}
          />
          <NumberField
            label="Unfulfilled Orders"
            value={form.sales_data.unfulfilled_orders}
            step="1"
            onChange={(v) =>
              setForm({ ...form, sales_data: { ...form.sales_data, unfulfilled_orders: v } })
            }
          />
          <NotesField
            value={form.sales_data.notes}
            onChange={(v) => setForm({ ...form, sales_data: { ...form.sales_data, notes: v } })}
          />
        </div>
      </section>

      {/* 4. Finance */}
      <section className="rounded-xl border border-slate-800 bg-[#0B1120]/70 p-4">
        <h4 className="mb-3 text-xs font-semibold uppercase tracking-wider text-cyan-400">
          4. Finance Domain
        </h4>
        <div className="grid gap-3 sm:grid-cols-3">
          <NumberField
            label="Receivables Overdue (₹)"
            value={form.finance_data.receivables_overdue_inr}
            step="1000"
            onChange={(v) =>
              setForm({ ...form, finance_data: { ...form.finance_data, receivables_overdue_inr: v } })
            }
          />
          <NumberField
            label="Collection Lag (days)"
            value={form.finance_data.collection_lag_days}
            onChange={(v) =>
              setForm({ ...form, finance_data: { ...form.finance_data, collection_lag_days: v } })
            }
          />
          <NumberField
            label="Cash Gap (₹)"
            value={form.finance_data.cash_gap_inr}
            step="1000"
            onChange={(v) =>
              setForm({ ...form, finance_data: { ...form.finance_data, cash_gap_inr: v } })
            }
          />
          <NotesField
            value={form.finance_data.notes}
            onChange={(v) => setForm({ ...form, finance_data: { ...form.finance_data, notes: v } })}
          />
        </div>
      </section>

      {/* 5. Customer Health Signals */}
      <section className="rounded-xl border border-slate-800 bg-[#0B1120]/70 p-4">
        <h4 className="mb-3 text-xs font-semibold uppercase tracking-wider text-cyan-400">
          5. Customer Health Signals
        </h4>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <NumberField
            label="CSAT Score (0–100)"
            value={form.customer_signal_data.csat_score}
            onChange={(v) =>
              setForm({
                ...form,
                customer_signal_data: { ...form.customer_signal_data, csat_score: v },
              })
            }
          />
          <NumberField
            label="Open Support Tickets"
            value={form.customer_signal_data.open_tickets}
            step="1"
            onChange={(v) =>
              setForm({
                ...form,
                customer_signal_data: { ...form.customer_signal_data, open_tickets: v },
              })
            }
          />
          <NumberField
            label="Churn Risk (%)"
            value={form.customer_signal_data.churn_risk_pct}
            onChange={(v) =>
              setForm({
                ...form,
                customer_signal_data: { ...form.customer_signal_data, churn_risk_pct: v },
              })
            }
          />
          <NumberField
            label="LTV at Risk (₹)"
            value={form.customer_signal_data.ltv_at_risk_inr}
            step="1000"
            onChange={(v) =>
              setForm({
                ...form,
                customer_signal_data: { ...form.customer_signal_data, ltv_at_risk_inr: v },
              })
            }
          />
          <NotesField
            value={form.customer_signal_data.notes}
            onChange={(v) =>
              setForm({ ...form, customer_signal_data: { ...form.customer_signal_data, notes: v } })
            }
          />
        </div>
      </section>

      {showConsent && (
        <label className="flex items-start gap-2.5 rounded-xl border border-slate-800 bg-slate-900/50 p-3.5 text-xs text-slate-300">
          <input
            type="checkbox"
            checked={form.consent_accepted}
            onChange={(e) => setForm({ ...form, consent_accepted: e.target.checked })}
            className="mt-0.5 h-4 w-4 accent-cyan-500"
          />
          <span>
            I authorize SENTINEX AI to process these 5 operational signal domains inside an isolated
            client namespace for predictive risk analysis.
          </span>
        </label>
      )}

      <div className="flex justify-end">
        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 rounded-xl bg-cyan-500 px-5 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-cyan-400 disabled:opacity-60"
        >
          {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
          {submitLabel}
        </button>
      </div>
    </form>
  )
}
