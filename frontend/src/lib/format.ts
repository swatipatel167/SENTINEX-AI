export function formatINR(amount: number): string {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(amount || 0)
}

export function formatLakhs(lakhs: number | null | undefined): string {
  if (lakhs == null) return '—'
  return `₹${lakhs.toFixed(2)}L`
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function timeAgo(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  const diffSec = Math.floor((Date.now() - d.getTime()) / 1000)
  if (diffSec < 60) return 'just now'
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`
  return `${Math.floor(diffSec / 86400)}d ago`
}

export function healthColor(score: number | null | undefined): string {
  if (score == null) return 'text-slate-400'
  if (score >= 80) return 'text-emerald-400'
  if (score >= 65) return 'text-amber-400'
  return 'text-rose-400'
}

export function healthBg(score: number | null | undefined): string {
  if (score == null) return 'bg-slate-800/70 border-slate-700'
  if (score >= 80) return 'bg-emerald-500/10 border-emerald-500/30'
  if (score >= 65) return 'bg-amber-500/10 border-amber-500/30'
  return 'bg-rose-500/10 border-rose-500/30'
}
