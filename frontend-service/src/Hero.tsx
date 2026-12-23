import { useEffect, useState } from 'react'
import { Check, Pause, Play } from 'lucide-react'
import { cx } from './ui'

export const heroStages = [
  { k: 'Hero_01_Unhealthy', n: 'A', t: 'Unhealthy code', d: 'Duplication, FIXMEs, complexity and cycles enter the pipeline' },
  { k: 'Hero_02_Evidence', n: 'B', t: 'Evidence collection', d: 'Git, SonarQube, architecture and SATD signals attach to artifacts' },
  { k: 'Hero_03_Analysis', n: 'C', t: 'Analysis', d: 'Four evidence streams converge into one assessment pipeline' },
  { k: 'Hero_04_Transformation', n: 'D', t: 'Transformation', d: 'Risk, impact and effort resolve; dependencies reorganize' },
  { k: 'Hero_05_Healthy', n: 'E', t: 'Healthy code', d: 'Structured code, reduced risk and a ranked, actionable backlog' },
]

const frags = [
  { t: 'retry>3 && !paid // FIXME', tag: 'SATD', bad: 'FIXME' },
  { t: 'processPayment(o,c,x,y,z)', tag: 'DUP', bad: 'dup x3' },
  { t: 'class PaymentService {…}', tag: 'CX', bad: 'cx 24' },
  { t: 'import OrderService ↔', tag: 'CYC', bad: 'cycle' },
  { t: 'catch (Exception e) { }', tag: 'BUG', bad: 'bug-fix' },
  { t: 'legacyRound(amt) // TODO', tag: 'TD', bad: 'smell' },
]
const goodText = ['RetryPolicy.apply()', 'PaymentProcessor', 'PaymentService', 'LedgerPort', 'ErrorMapper', 'RoundingStrategy']
const jitter = [[-6, 10], [8, -14], [-10, 22], [5, -6], [-4, 16], [9, -10]]

function pos(i: number, s: number) {
  const [rot, dx] = jitter[i]
  if (s <= 1) return { x: 28 + (i % 2) * 36 + dx + (s === 1 ? 22 : 0), y: 66 + i * 62, r: rot, k: 1 }
  if (s === 2) return { x: 404 + (i % 2) * 8, y: 150 + i * 40, r: 0, k: 0.55 }
  if (s === 3) return { x: 520, y: 150 + i * 40, r: i % 2 ? 2 : -2, k: 0.55 }
  return { x: 790, y: 66 + i * 62, r: 0, k: 1 }
}

export function Hero({ stage, className }: { stage: number; className?: string }) {
  const s = stage
  const healthy = s >= 3
  const sources = [
    { n: 'Git History', c: '#ff9f5a', y: 58 }, { n: 'SonarQube', c: '#4fa3ff', y: 112 }, { n: 'Architecture', c: '#b58cff', y: 166 }, { n: 'SATD', c: '#f2d15c', y: 220 },
  ]
  const steps = ['Evidence', 'Assessment', 'Risk · Impact · Effort', 'Priority']
  return (
    <svg viewBox="0 0 1100 540" className={cx('w-full', className)} role="img" aria-label={`TRACE hero state ${heroStages[s].t}: ${heroStages[s].d}`}>
      <defs>
        <linearGradient id="beam" x1="0" x2="1"><stop offset="0" stopColor="#906cc3" stopOpacity="0" /><stop offset=".5" stopColor="#bfa8df" /><stop offset="1" stopColor="#4fd8a4" /></linearGradient>
        <radialGradient id="core"><stop offset="0" stopColor="#906cc3" stopOpacity=".55" /><stop offset="1" stopColor="#511b9d" stopOpacity="0" /></radialGradient>
        <filter id="hg"><feGaussianBlur stdDeviation="6" /></filter>
      </defs>

      {/* corridor */}
      <ellipse cx="515" cy="270" rx="230" ry="180" fill="url(#core)" opacity={s >= 2 ? 1 : 0.35} style={{ transition: 'opacity 1s' }} />
      {[0, 1, 2, 3, 4, 5, 6].map((i) => {
        const x = 340 + i * 58, ry = 196 - Math.sin((i / 6) * Math.PI) * 74
        return (
          <g key={i} style={{ transition: 'opacity .9s', transitionDelay: `${i * 70}ms` }} opacity={s >= 2 ? 1 : 0.3}>
            <ellipse cx={x} cy="270" rx={ry * 0.2} ry={ry} fill="none" stroke={s >= 2 ? '#bfa8df' : '#906cc3'} strokeWidth={s >= 2 ? 1.8 : 1} opacity={s >= 2 ? 0.85 : 0.5} />
            {s >= 2 && s < 4 && <ellipse cx={x} cy="270" rx={ry * 0.2} ry={ry} fill="none" stroke="#bfa8df" className="pulse-ring" style={{ animationDelay: `${i * 160}ms` }} />}
          </g>
        )
      })}
      <path d="M340 74 Q515 120 688 74 M340 466 Q515 420 688 466" stroke="#906cc3" strokeOpacity=".35" fill="none" />
      {/* refinery core */}
      <g style={{ transition: 'opacity .8s' }} opacity={s >= 2 ? 1 : 0.25}>
        <rect x="455" y="238" width="120" height="64" rx="16" fill="rgba(81,27,157,.45)" stroke="#bfa8df" strokeOpacity=".6" />
        <text x="515" y="266" textAnchor="middle" fontSize="12" fontWeight="800" fill="#f3effa">TRACE</text>
        <text x="515" y="284" textAnchor="middle" fontSize="9" className="mono" fill="#bfa8df">EVIDENCE REFINERY</text>
      </g>

      {/* tangled dependency lines (left) -> clean (right) */}
      <g opacity={s <= 1 ? 0.8 : 0} style={{ transition: 'opacity .8s' }}>
        <path d="M60 110 C180 40 200 300 90 330 S250 120 230 400 M80 220 C220 200 60 360 250 420 M40 380 C160 300 260 340 140 130" stroke="#ff6b81" strokeOpacity=".5" fill="none" strokeWidth="1.2" />
      </g>
      <g opacity={s >= 4 ? 1 : 0} style={{ transition: 'opacity 1s .4s' }}>
        <path d="M770 88 V400 M770 150 H790 M770 212 H790 M770 274 H790 M770 336 H790 M770 398 H790" stroke="#4fd8a4" strokeOpacity=".6" fill="none" strokeWidth="1.5" />
      </g>

      {/* evidence streams */}
      {sources.map((e, i) => (
        <g key={e.n} opacity={s >= 1 && s < 4 ? 1 : s >= 4 ? 0.25 : 0} style={{ transition: 'opacity .7s', transitionDelay: `${i * 120}ms` }}>
          <path d={`M300 ${e.y} C380 ${e.y} 380 270 455 270`} stroke={e.c} strokeWidth="2" fill="none" className={s >= 2 ? 'flow' : ''} strokeOpacity={s >= 2 ? 1 : 0.5} strokeDasharray={s >= 2 ? undefined : '2 6'} />
          <rect x="190" y={e.y - 13} width="110" height="26" rx="8" fill="var(--bg)" stroke={e.c} />
          <circle cx="204" cy={e.y} r="4" fill={e.c} />
          <text x="214" y={e.y + 4} fontSize="11" fontWeight="600" fill={e.c}>{e.n}</text>
        </g>
      ))}
      <path d="M575 270 H790" stroke="url(#beam)" strokeWidth={s >= 2 ? 4 : 0} fill="none" opacity={s >= 2 ? 1 : 0} className={s >= 2 ? 'flow' : ''} style={{ transition: 'all .8s' }} />

      {/* code fragments */}
      {frags.map((f, i) => {
        const p = pos(i, s)
        const col = healthy ? '#4fd8a4' : s === 1 || s === 2 ? '#f2a05a' : '#ff6b81'
        return (
          <g key={i} style={{ transform: `translate(${p.x}px,${p.y}px) rotate(${p.r}deg) scale(${p.k})`, transition: 'transform 1.2s cubic-bezier(.6,.1,.2,1)', transitionDelay: `${i * 60}ms` }}>
            <rect width="240" height="44" rx="10" fill="var(--surface)" stroke={col} strokeOpacity=".7" style={{ transition: 'stroke .8s' }} />
            {s <= 1 && <rect x="-4" y="4" width="240" height="44" rx="10" fill="none" stroke="#ff6b81" strokeOpacity=".25" transform="rotate(2)" />}
            <text x="14" y="26" className="mono" fontSize="12" fill="var(--fg)">{healthy ? goodText[i] : f.t}</text>
            <g transform="translate(168 6)">
              <rect width="64" height="14" rx="7" fill={col} fillOpacity=".18" />
              <text x="32" y="10.5" textAnchor="middle" fontSize="8.5" fontWeight="700" className="mono" fill={col}>{healthy ? (s === 4 ? '✓ clean' : 'resolving') : f.bad}</text>
            </g>
            {s === 0 && i % 2 === 0 && <circle cx="236" cy="4" r="5" fill="#ff6b81" className="pulse-ring" />}
          </g>
        )
      })}

      {/* pipeline steps */}
      {steps.map((t, i) => {
        const active = s === i + 1
        const done = s > i + 1
        const x = 320 + i * 125
        return (
          <g key={t} opacity={s === 0 ? 0.25 : 1} style={{ transition: 'opacity .6s' }}>
            <rect x={x - 54} y="492" width="112" height="26" rx="13" fill={active ? '#511b9d' : 'var(--surface)'} stroke={active ? '#bfa8df' : 'var(--line-strong)'} style={{ transition: 'all .5s' }} />
            <text x={x + 2} y="509" textAnchor="middle" fontSize="10" fontWeight="600" fill={active ? '#fff' : done ? '#4fd8a4' : 'var(--fg-2)'}>{done ? '✓ ' : ''}{t}</text>
            {i < 3 && <path d={`M${x + 62} 505 H${x + 68}`} stroke="var(--line-strong)" />}
          </g>
        )
      })}
    </svg>
  )
}

export function HeroPlayer() {
  const [stage, setStage] = useState(0)
  const [playing, setPlaying] = useState(true)
  const reduced = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  useEffect(() => {
    if (!playing || reduced) return
    const t = setInterval(() => setStage((v) => (v + 1) % 5), 3600)
    return () => clearInterval(t)
  }, [playing, reduced])
  const outcomes = ['Healthy code', 'Reduced risk', 'Improved architecture', 'Actionable priority']
  return (
    <div>
      <Hero stage={stage} />
      <div className="mt-2 flex flex-wrap items-center gap-3">
        <button className="iconbtn" aria-label={playing ? 'Pause animation' : 'Play animation'} onClick={() => setPlaying((p) => !p)}>{playing ? <Pause size={16} /> : <Play size={16} />}</button>
        <div className="flex gap-1.5" role="tablist" aria-label="Hero states">
          {heroStages.map((h, i) => (
            <button key={h.k} role="tab" aria-selected={stage === i} onClick={() => { setStage(i); setPlaying(false) }} className={cx('mono h-9 rounded-lg border px-3 text-xs transition-colors', stage === i ? 'border-[#bfa8df] bg-[#511b9d] text-white' : 'border-line text-fg2 hover:text-fg')}>{h.n} · {h.t.split(' ')[0]}</button>
          ))}
        </div>
        <p className="min-w-[220px] flex-1 text-sm text-fg2" aria-live="polite">{heroStages[stage].d}</p>
      </div>
      <div className="mt-4 grid grid-cols-2 gap-2 md:grid-cols-4">
        {outcomes.map((o) => (
          <div key={o} className={cx('flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-semibold transition-all duration-700', stage === 4 ? 'border-ok/50 text-ok opacity-100' : 'border-line text-fg3 opacity-50')}>
            <Check size={14} />{o}
          </div>
        ))}
      </div>
    </div>
  )
}
