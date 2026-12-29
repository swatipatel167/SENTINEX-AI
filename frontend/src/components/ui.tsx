import { useEffect, type ReactNode } from 'react'
import { Loader2, ShieldAlert, X } from 'lucide-react'

export function SeverityBadge({ severity }: { severity: string }) {
  const s = severity.toUpperCase()
  const cls =
    s === 'HIGH'
      ? 'bg-rose-500/15 text-rose-300 border-rose-500/35'
      : s === 'MEDIUM'
        ? 'bg-amber-500/15 text-amber-300 border-amber-500/35'
        : 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35'
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold tracking-wide ${cls}`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          s === 'HIGH' ? 'bg-rose-400' : s === 'MEDIUM' ? 'bg-amber-400' : 'bg-emerald-400'
        }`}
      />
      {s}
    </span>
  )
}

export function RunStatusPill({ status }: { status: string | null | undefined }) {
  const s = (status || 'none').toLowerCase()
  const map: Record<string, string> = {
    completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
    processing: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/35',
    queued: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
    failed: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
    skipped: 'bg-slate-700/40 text-slate-400 border-slate-600/40',
    none: 'bg-slate-800 text-slate-400 border-slate-700',
  }
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium capitalize ${map[s] || map.none}`}
    >
      {s === 'processing' && <Loader2 className="h-3 w-3 animate-spin" />}
      {s === 'none' ? 'No runs' : s}
    </span>
  )
}

export function ExecutionModeBadge({ mode }: { mode: string | null | undefined }) {
  const m = (mode || 'mock').toLowerCase()
  const config: Record<string, { label: string; cls: string }> = {
    live: {
      label: 'Live OpenAI',
      cls: 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300',
    },
    hybrid_live: {
      label: 'Hybrid Live',
      cls: 'border-cyan-500/40 bg-cyan-500/15 text-cyan-300',
    },
    live_fallback: {
      label: 'Fallback (Deterministic)',
      cls: 'border-amber-500/40 bg-amber-500/15 text-amber-300',
    },
    skipped: {
      label: 'Skipped',
      cls: 'border-slate-700 bg-slate-800/60 text-slate-400',
    },
    mock: {
      label: 'Simulated',
      cls: 'border-slate-600/70 bg-slate-800/80 text-slate-300',
    },
  }
  const entry = config[m] || { label: m, cls: config.mock.cls }
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wide ${entry.cls}`}
    >
      {entry.label}
    </span>
  )
}

export function KpiCard({
  label,
  value,
  sublabel,
  accent = 'cyan',
  icon,
}: {
  label: string
  value: string | number
  sublabel?: string
  accent?: 'cyan' | 'emerald' | 'amber' | 'rose' | 'slate'
  icon?: ReactNode
}) {
  const ring = {
    cyan: 'text-cyan-400 bg-cyan-500/10 border-cyan-500/25',
    emerald: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/25',
    amber: 'text-amber-400 bg-amber-500/10 border-amber-500/25',
    rose: 'text-rose-400 bg-rose-500/10 border-rose-500/25',
    slate: 'text-slate-300 bg-slate-700/30 border-slate-600/40',
  }[accent]

  return (
    <div className="rounded-xl border border-slate-800/90 bg-[#0F1623] p-4 shadow-sm transition-colors hover:border-slate-700">
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{label}</p>
        {icon && <div className={`rounded-lg border p-1.5 ${ring}`}>{icon}</div>}
      </div>
      <div className="mt-2.5 text-2xl font-bold tracking-tight text-slate-50 tabular-nums">{value}</div>
      {sublabel && <p className="mt-1 text-xs text-slate-400">{sublabel}</p>}
    </div>
  )
}

export function LoadingScreen({ label = 'Loading workspace...' }: { label?: string }) {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center gap-3 text-slate-400">
      <Loader2 className="h-7 w-7 animate-spin text-cyan-400" />
      <p className="text-sm">{label}</p>
    </div>
  )
}

export function ErrorBanner({ message, onDismiss }: { message: string; onDismiss?: () => void }) {
  return (
    <div className="flex items-center justify-between gap-3 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
      <div className="flex items-center gap-2">
        <ShieldAlert className="h-4 w-4 shrink-0 text-rose-400" />
        <span>{message}</span>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="rounded p-1 text-rose-300 hover:bg-rose-500/20"
          aria-label="Dismiss error"
        >
          <X className="h-4 w-4" />
        </button>
      )}
    </div>
  )
}

export function Modal({
  open,
  title,
  subtitle,
  onClose,
  maxWidth = 'max-w-2xl',
  children,
}: {
  open: boolean
  title: string
  subtitle?: string
  onClose: () => void
  maxWidth?: string
  children: ReactNode
}) {
  useEffect(() => {
    if (!open) return
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [open, onClose])

  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <div
        className={`flex max-h-[90vh] w-full ${maxWidth} flex-col overflow-hidden rounded-2xl border border-slate-700/80 bg-[#0F1623] shadow-2xl`}
      >
        <div className="flex items-start justify-between border-b border-slate-800 px-6 py-4">
          <div>
            <h3 className="text-lg font-semibold text-slate-100">{title}</h3>
            {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-800 hover:text-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="overflow-y-auto px-6 py-5">{children}</div>
      </div>
    </div>
  )
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon: ReactNode
  title: string
  description: string
  action?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-800 bg-[#0D131F]/60 px-6 py-12 text-center">
      <div className="mb-3 rounded-xl border border-slate-800 bg-slate-900 p-3 text-slate-400">{icon}</div>
      <h4 className="text-sm font-semibold text-slate-200">{title}</h4>
      <p className="mt-1 max-w-md text-xs text-slate-400">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}
