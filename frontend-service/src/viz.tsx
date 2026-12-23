import type { N } from './architectureData'
import { useState, useId, useRef, useEffect } from 'react'
import { ZoomIn, ZoomOut, Maximize2 } from 'lucide-react'
import { Risk } from './data'

const riskCol: Record<string, string> = { Critical: 'var(--crit)', High: 'var(--high)', Medium: 'var(--med)', Low: 'var(--low)', Resolved: 'var(--ok)' }
export const riskColor = (r: string) => riskCol[r]

/* ---------- line / area chart ---------- */
export function LineChart({ data, keyName, color = 'var(--accent-strong)', h = 180, unit = '', good = 'down', forecastStart }: { data: { d: string; [k: string]: number | string }[]; keyName: string; color?: string; h?: number; unit?: string; good?: 'down' | 'up'; forecastStart?: number }) {
  const [w, setWidth] = useState(560)
  const svg = useRef<SVGSVGElement>(null)
  useEffect(() => { const observer = new ResizeObserver(([entry]) => setWidth(Math.max(280, Math.round(entry.contentRect.width)))); if (svg.current) observer.observe(svg.current); return () => observer.disconnect() }, [])
  const pad = { l: 48, r: 42, t: 30, b: 34 }
  const vals = data.map((x) => Number(x[keyName]))
  const max = Math.max(1, ...vals) * 1.1, min = 0
  const X = (i: number) => pad.l + (i * (w - pad.l - pad.r)) / Math.max(1, data.length - 1)
  const Y = (v: number) => pad.t + (1 - (v - min) / (max - min)) * (h - pad.t - pad.b)
  const pts = vals.map((v, i) => `${X(i)},${Y(v)}`).join(' ')
  const [hover, setHover] = useState<number | null>(null)
  const id = useId().replace(/:/g, '')
  return (
    <div>
    <svg ref={svg} viewBox={`0 0 ${w} ${h}`} className="w-full" aria-label={`${keyName} trend from ${vals[0]} to ${vals[vals.length - 1]}`}>
      <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={color} stopOpacity=".35" /><stop offset="1" stopColor={color} stopOpacity="0" /></linearGradient></defs>
      {[0, 0.5, 1].map((t) => <g key={t}><line x1={pad.l} x2={w - pad.r} y1={Y(max * t / 1.1)} y2={Y(max * t / 1.1)} stroke="var(--line)" /><text x={pad.l - 8} y={Y(max * t / 1.1) + 4} textAnchor="end" className="mono" fontSize="10" fill="var(--fg-3)">{Math.round(max * t / 1.1)}</text></g>)}
      {data.length > 0 && <polygon points={`${X(0)},${h - pad.b} ${pts} ${X(data.length - 1)},${h - pad.b}`} fill={`url(#${id})`} />}
      {forecastStart !== undefined && <><rect x={X(forecastStart)} y={pad.t} width={w - pad.r - X(forecastStart)} height={h - pad.t - pad.b} fill="var(--accent)" opacity=".04" /><line x1={X(forecastStart)} x2={X(forecastStart)} y1={pad.t} y2={h - pad.b} stroke="var(--accent)" strokeDasharray="3 4" /></>}
      <polyline points={forecastStart === undefined ? pts : vals.slice(0, forecastStart + 1).map((value, index) => `${X(index)},${Y(value)}`).join(' ')} fill="none" stroke={color} strokeWidth="2.5" strokeLinejoin="round" />
      {forecastStart !== undefined && <polyline points={vals.slice(forecastStart).map((value, index) => `${X(index + forecastStart)},${Y(value)}`).join(' ')} fill="none" stroke={color} strokeWidth="2.5" strokeDasharray="5 5" />}
      {vals.map((v, i) => (
        <g key={i} tabIndex={0} onFocus={() => setHover(i)} onBlur={() => setHover(null)} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} aria-label={`${data[i].d}: ${v}${unit}`}>
          <rect x={X(i) - 20} y={0} width="40" height={h} fill="transparent" />
          <circle cx={X(i)} cy={Y(v)} r={hover === i || i === vals.length - 1 ? 5 : 3} fill="var(--bg)" stroke={color} strokeWidth="2" />
          {(w > 380 || i === 0 || i === vals.length - 1 || i % 2 === 0) && <text x={X(i)} y={h - 8} textAnchor="middle" className="mono" fontSize="12" fill="var(--fg-2)">{data[i].d}</text>}
          {(hover === i || (hover === null && i === vals.length - 1)) && <text x={X(i)} y={Y(v) - 10} textAnchor="middle" fontSize="12" fontWeight="700" fill="var(--fg)" className="mono">{v}{unit}</text>}
        </g>
      ))}
    </svg>{data.length === 0 && <p className="py-4 text-center text-xs text-fg3">No comparable observations available</p>}</div>
  )
}
export function Spark({ vals, color = 'var(--accent)' }: { vals: number[]; color?: string }) {
  const max = Math.max(...vals), min = Math.min(...vals)
  const p = vals.map((v, i) => `${(i * 80) / (vals.length - 1)},${24 - ((v - min) / (max - min || 1)) * 22 - 1}`).join(' ')
  return <svg viewBox="0 0 80 24" className="h-6 w-20" aria-hidden><polyline points={p} fill="none" stroke={color} strokeWidth="1.8" /></svg>
}

/* ---------- hotspot bubble map: churn x complexity ---------- */
export function HotspotMap({ items, onPick }: { items: { f: string; m: string; x: number; y: number; r: number }[]; onPick: (f: string) => void }) {
  const { debts, archNodes } = useRepositoryData()
  const [h, setH] = useState<string | null>(null)
  return (
    <div><svg viewBox="0 0 560 360" className="w-full" aria-label="Hotspot map: churn on x axis, complexity on y axis, bubble size is evidence count">
      <rect x="40" y="10" width="510" height="310" fill="none" />
      <rect x="295" y="10" width="255" height="155" fill="var(--crit)" opacity=".06" />
      <text x="540" y="28" textAnchor="end" fontSize="10" fill="var(--crit)" className="mono">HIGH CHURN + HIGH COMPLEXITY</text>
      {[0, 1, 2, 3].map((i) => <line key={i} x1="40" x2="550" y1={10 + i * 103} y2={10 + i * 103} stroke="var(--line)" />)}
      {[0, 1, 2, 3, 4].map((i) => <line key={i} y1="10" y2="320" x1={40 + i * 127} x2={40 + i * 127} stroke="var(--line)" />)}
      <text x="295" y="348" textAnchor="middle" fontSize="11" fill="var(--fg-2)">Churn (changes / 90d, scale 0–100) →</text>
      <text transform="rotate(-90) translate(-165 14)" textAnchor="middle" fontSize="11" fill="var(--fg-2)">Complexity (scale 0–30) →</text>
      {items.map((n, i) => {
        const debt = debts.find((entry) => entry.file === n.f)
        const architectural = archNodes.find((node) => node.id + '.java' === n.f)
        const churn = debt?.churn ?? architectural?.churn ?? n.x
        const complexity = debt?.cx ?? architectural?.cx ?? n.y * 0.3
        const cx = 40 + Math.min(1, churn / 100) * 510, cy = 320 - Math.min(1, complexity / 30) * 310
        const risk = debt?.status === 'Resolved' ? 'Resolved' : debt?.risk ?? architectural?.risk ?? 'Low'
        const col = riskColor(risk)
        const radius = debt ? 6 + debt.ev * 2 : n.r
        return (
          <g key={n.f} tabIndex={0} role="button" aria-label={`${n.f}, ${risk === 'Resolved' ? 'resolved' : risk + ' risk'}, ${debt?.ev ?? 0} evidence signals`} onClick={() => onPick(n.f)} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onPick(n.f) } }} onFocus={() => setH(n.f)} onBlur={() => setH(null)} onMouseEnter={() => setH(n.f)} onMouseLeave={() => setH(null)} className="cursor-pointer">
            <title>{`${n.f} · ${risk} · churn ${churn} · complexity ${complexity} · select to inspect evidence`}</title>
            <circle cx={cx} cy={cy} r={radius + 8} fill={col} opacity={h === n.f ? 0.28 : 0.12} style={{ transition: 'all .2s' }} />
            <circle cx={cx} cy={cy} r={radius} fill={col} fillOpacity=".35" stroke={col} strokeWidth="1.5" />
            {(radius > 14 || h === n.f) && <text x={cx} y={cy - radius - 12} textAnchor="middle" fontSize="11" fontWeight="600" fill="var(--fg)" className="mono">{n.f.replace('.java', '')}</text>}
            <text x={cx} y={cy + 3} textAnchor="middle" fontSize="9" fill="var(--fg)" className="mono">{risk === 'Resolved' ? '✓' : risk === 'High' || risk === 'Critical' ? '!' : i + 1}</text>
          </g>
        )
      })}
    </svg><RiskLegend /><p className="map-context">Position = churn × complexity · size = evidence count (unassessed artifacts are compact) · ! = high-risk lead · select or focus a node to inspect its evidence</p>{h && <p role="status" className="mono mt-2 break-all text-xs text-fg2">{h} · {debts.find((item) => item.file === h)?.risk ?? 'Medium'} risk</p>}</div>
  )
}

/* ---------- architecture software map ---------- */
export { archNodes, architectureEdges } from "./architectureData"
import { useRepositoryData } from "./RepositoryData"

export function ArchGraph({ selected, onSelect, showCycle = true, riskFilter = 'All', moduleFilter = 'All', pathFrom, compact, allowedIds, showLegend = true, pulse = true }: { selected?: string | null; onSelect?: (id: string) => void; showCycle?: boolean; riskFilter?: string; moduleFilter?: string; pathFrom?: string | null; compact?: boolean; allowedIds?: Set<string>; showLegend?: boolean; pulse?: boolean }) {
  const { debts, archNodes, architectureEdges: edges, clusters, cycleIds: cycle } = useRepositoryData()
  const [z, setZ] = useState(1)
  const [hover, setHover] = useState<string | null>(null)
  const get = (id: string) => archNodes.find((n) => n.id === id)!
  const focus = pathFrom ?? selected ?? hover
  const related = new Set<string>()
  if (focus) { related.add(focus); edges.forEach(([a, b]) => { if (a === focus) related.add(b); if (b === focus) related.add(a) }) }
  const visible = (n: N) => (!allowedIds || allowedIds.has(n.id)) && (riskFilter === 'All' || n.risk === riskFilter) && (moduleFilter === 'All' || n.cl === moduleFilter)
  const inCycle = (a: string, b: string) => showCycle && cycle.includes(a) && cycle.includes(b)
  return (
    <div className="relative">
      <svg viewBox="0 0 900 540" className="w-full" style={{ background: 'radial-gradient(ellipse at 50% 40%, rgba(112,67,176,.14), transparent 70%)', borderRadius: 16 }} role="group" aria-label="Architecture dependency map with six modules and one dependency cycle">
        <defs>
          <marker id="arr" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L8,4 L0,8z" fill="var(--fg-3)" /></marker>
          <marker id="arrc" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L8,4 L0,8z" fill="var(--crit)" /></marker>
          <filter id="glow"><feGaussianBlur stdDeviation="5" /></filter>
        </defs>
        <g style={{ transform: `scale(${z})`, transformOrigin: '450px 270px', transition: 'transform .35s ease' }}>
          {clusters.map((c) => (
            <g key={c.n} opacity={moduleFilter === 'All' || moduleFilter === c.n ? 1 : 0.25}>
              <rect x={c.x} y={c.y} width={c.w} height={c.h} rx="20" fill="rgba(144,108,195,.05)" stroke="var(--line-strong)" strokeDasharray="3 5" />
              <text x={c.x + 16} y={c.y + 24} fontSize="11" className="mono" fill="var(--fg-3)">{c.n}/</text>
            </g>
          ))}
          {edges.map(([a, b], i) => {
            const A = get(a), B = get(b)
            const cyc = inCycle(a, b)
            const dim = focus ? !(related.has(a) && related.has(b)) : false
            const dx = B.x - A.x, dy = B.y - A.y, len = Math.hypot(dx, dy)
            const sx = A.x + (dx / len) * A.r, sy = A.y + (dy / len) * A.r, ex = B.x - (dx / len) * (B.r + 4), ey = B.y - (dy / len) * (B.r + 4)
            const mx = (sx + ex) / 2 - dy * 0.08, my = (sy + ey) / 2 + dx * 0.08
            return <path key={i} d={`M${sx},${sy} Q${mx},${my} ${ex},${ey}`} fill="none" stroke={cyc ? 'var(--crit)' : 'var(--fg-3)'} strokeWidth={cyc ? 2.5 : 1.2} opacity={!visible(A) || !visible(B) ? 0.03 : dim ? 0.1 : cyc ? 1 : 0.55} markerEnd={`url(#${cyc ? 'arrc' : 'arr'})`} className={cyc && pulse ? 'flow' : ''} style={{ transition: 'opacity .25s' }} />
          })}
          {archNodes.map((n) => {
            const col = riskColor(debts.find((item) => item.file === `${n.id}.java`)?.status === 'Resolved' ? 'Resolved' : n.risk)
            const dim = !visible(n) || (focus ? !related.has(n.id) : false)
            const sel = selected === n.id
            return (
              <g key={n.id} tabIndex={0} role="button" aria-label={`${n.id}, ${n.risk} risk — select to inspect relationships`} onClick={() => onSelect?.(n.id)} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onSelect?.(n.id) } }} onFocus={() => setHover(n.id)} onBlur={() => setHover(null)} onMouseEnter={() => setHover(n.id)} onMouseLeave={() => setHover(null)} opacity={dim ? 0.18 : 1} className="cursor-pointer" style={{ transition: 'opacity .25s' }}>
                <title>{`${n.id}.java · ${n.risk} risk · churn ${n.churn} · complexity ${n.cx}`}</title>
                {n.risk !== 'Low' && <circle cx={n.x} cy={n.y} r={n.r + 8} fill={col} opacity=".28" filter="url(#glow)" />}
                {showCycle && cycle.includes(n.id) && <circle cx={n.x} cy={n.y} r={n.r + 7} fill="none" stroke="var(--crit)" strokeDasharray="3 3" />}
                {sel && <circle cx={n.x} cy={n.y} r={n.r + 12} fill="none" stroke="var(--accent)" strokeWidth="2" />}
                {n.kind === 'root' ? <rect x={n.x - n.r} y={n.y - n.r} width={n.r * 2} height={n.r * 2} rx="6" fill={col} fillOpacity=".3" stroke={col} strokeWidth="2" /> : n.kind === 'leaf' ? <circle cx={n.x} cy={n.y} r={n.r} fill="var(--bg)" stroke={col} strokeWidth="1.5" strokeDasharray="2 2" /> : <circle cx={n.x} cy={n.y} r={n.r} fill={col} fillOpacity=".35" stroke={col} strokeWidth="2" />}
                <text x={n.x} y={n.y + n.r + 14} textAnchor="middle" fontSize={compact ? 12 : 10.5} className="mono" fill="var(--fg)" fontWeight={sel ? 700 : 400}>{n.id}</text>
              </g>
            )
          })}
        </g>
      </svg>
      {!compact && (
        <div className="absolute right-3 top-3 flex flex-col gap-2">
          <button className="iconbtn bg-surface" aria-label="Zoom in" onClick={() => setZ((v) => Math.min(1.6, v + 0.2))}><ZoomIn size={16} /></button>
          <button className="iconbtn bg-surface" aria-label="Zoom out" onClick={() => setZ((v) => Math.max(0.6, v - 0.2))}><ZoomOut size={16} /></button>
          <button className="iconbtn bg-surface" aria-label="Reset view" onClick={() => setZ(1)}><Maximize2 size={16} /></button>
        </div>
      )}
      <RiskLegend /><p className="map-context">Size = churn · position = module grouping, not risk · arrows = source depends on target · dashed ring = cycle member · ◌ = small artifact · ■ = service entry point{onSelect ? ' · select a file to investigate' : ' · open Architecture for interactive investigation'}</p>
    </div>
  )
}
export function RiskLegend() {
  return <div className="flex flex-wrap gap-x-4 gap-y-2 text-[10px] text-fg2" aria-label="Risk color legend">{[['Critical', 'C', 'crit'], ['High risk', 'H', 'high'], ['Medium risk', 'M', 'med'], ['Low risk', 'L', 'low'], ['Resolved', '✓', 'ok']].map(([label, symbol, token]) => <span key={label} className="flex items-center gap-1.5"><span className="mono flex h-4 w-4 items-center justify-center rounded border" style={{ borderColor: `var(--${token})`, color: `var(--${token})` }}>{symbol}</span>{label}</span>)}</div>
}
