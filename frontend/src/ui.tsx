import { ReactNode, useState, createContext, useContext, useEffect, useRef, useId } from 'react'
import { Link } from 'react-router'
import {
  Flame, AlertTriangle, AlertOctagon, ArrowDown, Check, CircleDot, Clock, Loader2, XCircle, MinusCircle, GitCommitHorizontal,
  Radar, Network, MessageSquareWarning, Sparkles, TrendingUp, TrendingDown, Minus, Plus, Search, Info, ChevronRight, CircleDashed, CircleCheck, PlayCircle, ClipboardList, ArrowLeft, X,
} from 'lucide-react'
import { Src, Risk, DebtStatus, AnStatus } from './data'

export const cx = (...a: (string | false | undefined | null)[]) => a.filter(Boolean).join(' ')

/* ---------- toast ---------- */
const ToastCtx = createContext<(m: string) => void>(() => {})
export const useToast = () => useContext(ToastCtx)
export function ToastProvider({ children }: { children: ReactNode }) {
  const [msg, setMsg] = useState<string | null>(null)
  const show = (m: string) => { setMsg(m); setTimeout(() => setMsg(null), 2600) }
  return (
    <ToastCtx.Provider value={show}>
      {children}
      {msg && (
        <div role="status" className="s3 fade-up fixed bottom-6 right-6 z-[100] flex max-w-[calc(100vw-48px)] items-center gap-3 px-5 py-3 text-sm">
          <CircleCheck size={16} className="text-ok" /> {msg}
        </div>
      )}
    </ToastCtx.Provider>
  )
}

/* ---------- buttons ---------- */
type BtnProps = {
  variant?: 'primary' | 'secondary' | 'tertiary' | 'danger'
  size?: 'lg' | 'md' | 'sm'
  loading?: boolean
  selected?: boolean
  to?: string
  children: ReactNode
  onClick?: () => void
  disabled?: boolean
  className?: string
  title?: string
  "aria-label"?: string
  "aria-expanded"?: boolean
  "aria-controls"?: string
}
export function Button({ variant = 'primary', size = 'md', loading, selected, to, children, className, disabled, onClick, ...accessibility }: BtnProps) {
  const c = cx('btn', size !== 'lg' && size, `btn-${variant}`, selected && 'btn-selected', className)
  const inner = <>{loading && <Loader2 size={16} className="animate-spin" />}{children}</>
  if (to && !disabled) return <Link to={to} className={c} onClick={onClick} {...accessibility}>{inner}</Link>
  return <button type="button" className={c} disabled={disabled || loading} aria-pressed={selected} aria-busy={loading || undefined} onClick={onClick} {...accessibility}>{inner}</button>
}

/* ---------- semantic ---------- */
export const riskMeta: Record<Risk, { c: string; bg: string; icon: ReactNode }> = {
  Critical: { c: 'var(--crit)', bg: 'var(--crit-bg)', icon: <Flame size={12} /> },
  High: { c: 'var(--high)', bg: 'var(--high-bg)', icon: <AlertOctagon size={12} /> },
  Medium: { c: 'var(--med)', bg: 'var(--med-bg)', icon: <AlertTriangle size={12} /> },
  Low: { c: 'var(--low)', bg: 'var(--low-bg)', icon: <ArrowDown size={12} /> },
  Resolved: { c: 'var(--ok)', bg: 'var(--ok-bg)', icon: <Check size={12} /> },
}
export function Pill({ color, bg, icon, children, mono }: { color: string; bg: string; icon?: ReactNode; children: ReactNode; mono?: boolean }) {
  return (
    <span className={cx('inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap', mono && 'mono')} style={{ color, background: bg, border: `1px solid color-mix(in srgb, ${color} 30%, transparent)` }}>
      {icon}{children}
    </span>
  )
}
export const RiskBadge = ({ risk }: { risk: Risk }) => <Pill color={riskMeta[risk].c} bg={riskMeta[risk].bg} icon={riskMeta[risk].icon}>{risk}</Pill>

const dsMeta: Record<DebtStatus, { c: string; icon: ReactNode }> = {
  Detected: { c: 'var(--accent)', icon: <CircleDot size={12} /> },
  Planned: { c: 'var(--low)', icon: <ClipboardList size={12} /> },
  'In Progress': { c: 'var(--med)', icon: <PlayCircle size={12} /> },
  Resolved: { c: 'var(--ok)', icon: <CircleCheck size={12} /> },
}
export const StatusBadge = ({ s }: { s: DebtStatus }) => <Pill color={dsMeta[s].c} bg="transparent" icon={dsMeta[s].icon}>{s}</Pill>

const anMeta: Record<AnStatus, { c: string; icon: ReactNode }> = {
  Queued: { c: 'var(--fg-3)', icon: <Clock size={12} /> },
  Running: { c: 'var(--accent)', icon: <Loader2 size={12} className="animate-spin" /> },
  Completed: { c: 'var(--ok)', icon: <Check size={12} /> },
  Failed: { c: 'var(--crit)', icon: <XCircle size={12} /> },
  'Partially Completed': { c: 'var(--med)', icon: <AlertTriangle size={12} /> },
}
export const AnBadge = ({ s }: { s: AnStatus }) => <Pill color={anMeta[s].c} bg="transparent" icon={anMeta[s].icon}>{s}</Pill>

export const srcMeta: Record<Src, { c: string; icon: ReactNode; label: string }> = {
  Sonar: { c: '#4fa3ff', icon: <Radar size={12} />, label: 'SonarQube' },
  Git: { c: '#ff9f5a', icon: <GitCommitHorizontal size={12} />, label: 'Git History' },
  Arch: { c: '#b58cff', icon: <Network size={12} />, label: 'Architecture' },
  SATD: { c: '#f2d15c', icon: <MessageSquareWarning size={12} />, label: 'SATD' },
}
export function SrcChip({ s, off }: { s: Src; off?: boolean }) {
  const m = srcMeta[s]
  return (
    <span className="inline-flex items-center gap-1.5 rounded-lg px-2 py-0.5 text-xs font-medium whitespace-nowrap" style={{ color: off ? 'var(--fg-3)' : m.c, border: `1px ${off ? 'dashed' : 'solid'} color-mix(in srgb, ${off ? 'var(--fg-3)' : m.c} 35%, transparent)`, background: off ? 'transparent' : `color-mix(in srgb, ${m.c} 10%, transparent)` }}>
      {m.icon}{m.label}
    </span>
  )
}
export const SrcList = ({ list }: { list: Src[] }) => <div className="flex flex-wrap gap-1.5">{list.map((s) => <SrcChip key={s} s={s} />)}</div>

export const Level = ({ v }: { v: 'High' | 'Medium' | 'Low' }) => {
  const n = v === 'High' ? 3 : v === 'Medium' ? 2 : 1
  const col = v === 'High' ? 'var(--high)' : v === 'Medium' ? 'var(--med)' : 'var(--low)'
  return (
    <span className="inline-flex items-center gap-2 text-xs font-medium text-fg2">
      <span className="flex items-end gap-0.5" aria-hidden>
        {[1, 2, 3].map((i) => <span key={i} className="w-1 rounded-sm" style={{ height: 4 + i * 3, background: i <= n ? col : 'var(--line-strong)' }} />)}
      </span>{v}
    </span>
  )
}
export const Priority = ({ p }: { p: string }) => (
  <span className="mono inline-flex h-7 w-9 items-center justify-center rounded-lg text-xs font-semibold" style={{ background: p === 'P1' ? 'linear-gradient(180deg,#7043b0,#41167e)' : 'var(--surface-3)', color: p === 'P1' ? '#fff' : 'var(--fg)' }}>{p}</span>
)

/* kind of information — scientific hierarchy */
export type Kind = 'observed' | 'historical' | 'structural' | 'assessment' | 'priority' | 'ai' | 'projected'
const kindMeta: Record<Kind, { l: string; c: string }> = {
  observed: { l: 'OBSERVED', c: '#4fa3ff' }, historical: { l: 'HISTORICAL', c: '#ff9f5a' }, structural: { l: 'STRUCTURAL', c: '#b58cff' },
  assessment: { l: 'COMPUTED ASSESSMENT', c: 'var(--high)' }, priority: { l: 'PRIORITY', c: 'var(--accent)' }, ai: { l: 'AI INTERPRETATION', c: '#e8a6ff' }, projected: { l: 'PROJECTED · ESTIMATE', c: 'var(--med)' },
}
export const KindTag = ({ k }: { k: Kind }) => (
  <span className="mono inline-flex items-center gap-1 text-[10px] font-semibold tracking-widest" style={{ color: kindMeta[k].c }}>
    {k === 'ai' ? <Sparkles size={10} /> : <span className="h-1.5 w-1.5 rounded-full" style={{ background: kindMeta[k].c }} />}{kindMeta[k].l}
  </span>
)

export function Delta({ from, to, unit = '', good = 'down' }: { from: number | string; to: number | string; unit?: string; good?: 'down' | 'up' }) {
  const f = Number(from), t = Number(to)
  const dir = t === f ? 'same' : t < f ? 'down' : 'up'
  const improved = dir === 'same' ? null : dir === good
  const col = improved === null ? 'var(--fg-3)' : improved ? 'var(--ok)' : 'var(--crit)'
  const label = improved === null ? 'Unchanged' : improved ? 'Improved' : 'Worsened'
  return (
    <span className="inline-flex items-center gap-2">
      <span className="mono text-fg3 line-through decoration-1">{from}{unit}</span>
      <ChevronRight size={14} className="text-fg3" />
      <span className="mono text-base font-semibold text-fg">{to}{unit}</span>
      <span className="inline-flex items-center gap-1 text-xs font-semibold" style={{ color: col }}>
        {dir === 'down' ? <TrendingDown size={13} /> : dir === 'up' ? <TrendingUp size={13} /> : <Minus size={13} />}{label}
      </span>
    </span>
  )
}

/* ---------- layout helpers ---------- */
export function PageHeader({ eyebrow, title, desc, actions, crumbs }: { eyebrow?: string; title: string; desc?: string; actions?: ReactNode; crumbs?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        {crumbs && <div className="mb-2 flex flex-wrap items-center gap-1.5 text-xs text-fg3">{crumbs}</div>}
        {eyebrow && <div className="eyebrow mb-1">{eyebrow}</div>}
        <h1 className="text-[28px] font-extrabold leading-tight tracking-tight">{title}</h1>
        {desc && <p className="mt-1 max-w-2xl text-fg2">{desc}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  )
}
export const Crumb = ({ to, children }: { to?: string; children: ReactNode }) => (
  <>{to ? <Link to={to} className="hover:text-fg underline-offset-2 hover:underline">{children}</Link> : <span className="text-fg2">{children}</span>}<ChevronRight size={12} className="last:hidden" /></>
)
export const Card = ({ children, className, level = 1 }: { children: ReactNode; className?: string; level?: 1 | 2 | 3 }) => (
  <section className={cx(level === 1 ? 's1' : level === 2 ? 's2' : 's3', 'min-w-0 p-5', className)}>{children}</section>
)
export const CardTitle = ({ title, q, right }: { title: string; q?: string; right?: ReactNode }) => (
  <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
    <div className="min-w-0 flex-1 basis-44"><h3 className="text-[15px] font-bold">{title}</h3>{q && <p className="text-xs text-fg3">{q}</p>}</div>{right}
  </div>
)
export function Tabs<T extends string>({ items, value, onChange }: { items: T[]; value: T; onChange: (v: T) => void }) {
  return (
    <div role="group" aria-label="View options" className="inline-flex flex-wrap gap-1 rounded-xl border border-line bg-deep p-1">
      {items.map((i) => (
        <button key={i} type="button" aria-pressed={value === i} onClick={() => onChange(i)} className={cx('h-9 rounded-lg border border-transparent px-3 text-xs font-semibold transition-colors', value === i ? 'selection-active' : 'text-fg2 hover:text-fg')}>{i}</button>
      ))}
    </div>
  )
}
export function SearchBox({ value, onChange, placeholder, showIcon = true, onSubmit }: { value: string; onChange: (v: string) => void; placeholder: string; showIcon?: boolean; onSubmit?: () => void }) {
  return (
    <label className="relative block min-w-0 w-full sm:w-auto sm:min-w-[220px]">
      {showIcon && <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-fg3" />}
      <input aria-label={placeholder} className={cx("input", showIcon && "!pl-9")} value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} onKeyDown={(event) => { if (event.key === "Enter" && !event.nativeEvent.isComposing) onSubmit?.() }} />
    </label>
  )
}
export function Select({ value, onChange, options, label }: { value: string; onChange: (v: string) => void; options: string[]; label: string }) {
  return (
    <label className="control-label"><span>{label}</span><select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)} className="input cursor-pointer">
      {options.map((o) => <option key={o} value={o}>{o}</option>)}
    </select></label>
  )
}
export function Empty({ icon, title, desc, cta }: { icon: ReactNode; title: string; desc: string; cta?: ReactNode }) {
  return (
    <div className="s1 dotgrid flex flex-col items-center gap-3 px-6 py-14 text-center">
      <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-linestrong bg-surface2 text-accent">{icon}</div>
      <h3 className="text-lg font-bold">{title}</h3>
      <p className="max-w-md text-fg2">{desc}</p>
      {cta}
    </div>
  )
}
export function ErrorState({ title, desc, actions, tone = 'crit' }: { title: string; desc: string; actions: ReactNode; tone?: 'crit' | 'med' }) {
  const c = tone === 'crit' ? 'var(--crit)' : 'var(--med)'
  return (
    <div role="alert" className="s1 flex gap-4 p-5" style={{ borderColor: `color-mix(in srgb, ${c} 40%, transparent)` }}>
      <div className="mt-0.5" style={{ color: c }}><AlertTriangle size={20} /></div>
      <div className="min-w-0 flex-1"><h4 className="font-bold">{title}</h4><p className="mt-0.5 text-fg2">{desc}</p><div className="mt-3 flex flex-wrap gap-2">{actions}</div></div>
    </div>
  )
}
export const Skeleton = ({ className }: { className?: string }) => <div className={cx('skel', className)} aria-hidden />
export function Meter({ v, max = 100, color = 'var(--accent-strong)' }: { v: number; max?: number; color?: string }) {
  return <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface3"><div className="h-full rounded-full transition-all duration-500" style={{ width: `${Math.max(0, Math.min(100, v / (max || 1) * 100))}%`, background: color }} /></div>
}
export function Code({ children, title }: { children: ReactNode; title?: string }) {
  return (
    <div className="min-w-0 max-w-full overflow-hidden rounded-xl border border-line bg-deep">
      {title && <div className="mono flex items-center gap-2 border-b border-line px-4 py-2 text-xs text-fg3"><span className="h-2 w-2 rounded-full bg-crit/70" /><span className="h-2 w-2 rounded-full bg-med/70" /><span className="h-2 w-2 rounded-full bg-ok/70" /><span className="ml-2">{title}</span></div>}
      <pre className="mono overflow-x-auto p-4 text-[12.5px] leading-6 text-fg2">{children}</pre>
    </div>
  )
}
export const Stat = ({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) => (
  <div><div className="eyebrow">{label}</div><div className="mt-1 text-xl font-bold">{value}</div>{sub && <div className="text-xs text-fg3">{sub}</div>}</div>
)
export const Info2 = ({ children }: { children: ReactNode }) => (
  <p className="flex items-start gap-2 text-xs text-fg3"><Info size={13} className="mt-0.5 shrink-0" />{children}</p>
)
export { Plus, CircleDashed, MinusCircle }

export function Dialog({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) {
  const panel = useRef<HTMLDivElement>(null)
  const titleId = useId()
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null
    const root = panel.current!
    const focusable = () => Array.from(root.querySelectorAll<HTMLElement>('button:not(:disabled), a[href], input, select, textarea, [tabindex="0"]'))
    ;(focusable()[0] ?? root).focus()
    const key = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
      if (event.key === 'Tab') {
        const items = focusable(), first = items[0], last = items[items.length - 1]
        if (!items.length) { event.preventDefault(); root.focus() }
        else if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus() }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus() }
      }
    }
    document.addEventListener('keydown', key)
    return () => { document.removeEventListener('keydown', key); previous?.focus() }
  }, [onClose])
  return <div className="dialog-backdrop" onClick={onClose}><div ref={panel} tabIndex={-1} role="dialog" aria-modal="true" aria-labelledby={titleId} className="s3 dialog-panel" onClick={(event) => event.stopPropagation()}><h2 id={titleId} className="mb-3 text-xl font-bold">{title}</h2>{children}</div></div>
}

// Demonstration-only state copy belongs in the Components & states gallery, not product flows.
export const PrototypeNotice = ({ children: _children }: { children?: ReactNode }) => null

export function Github({ size = 20 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden>
      <path d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.58.1.79-.25.79-.56v-2c-3.2.7-3.88-1.36-3.88-1.36-.52-1.33-1.28-1.69-1.28-1.69-1.04-.71.08-.7.08-.7 1.15.08 1.76 1.19 1.76 1.19 1.03 1.76 2.69 1.25 3.35.96.1-.75.4-1.25.73-1.54-2.55-.29-5.24-1.28-5.24-5.69 0-1.26.45-2.28 1.19-3.09-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a10.97 10.97 0 0 1 5.78 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.81 1.19 1.83 1.19 3.09 0 4.42-2.69 5.4-5.26 5.68.41.36.78 1.06.78 2.14v3.17c0 .31.21.67.8.56A11.51 11.51 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5z" />
    </svg>
  )
}
