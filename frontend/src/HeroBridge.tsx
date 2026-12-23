import { memo, useCallback, useEffect, useRef, useState, type ReactNode, type SVGProps } from 'react'
import { Check, Pause, Play } from 'lucide-react'
import { cx } from './ui'

/* ───────── isometric projection (x = along bridge, y = across, z = up) ───────── */
const S = 5.2
const CA = Math.cos((20 * Math.PI) / 180)
const SA = Math.sin((20 * Math.PI) / 180)
const CB = Math.cos((30 * Math.PI) / 180)
const SB = Math.sin((30 * Math.PI) / 180)
const OX = 96
const OY = 372
const EX: [number, number] = [CA * S, -SA * S]
const EY: [number, number] = [CB * S, SB * S]
const P = (x: number, y: number, z = 0): [number, number] => [OX + x * EX[0] + y * EY[0], OY + x * EX[1] + y * EY[1] - z * S]
const pt = (p: number[]) => P(p[0], p[1], p[2]).map((n) => n.toFixed(1)).join(',')
const pts = (a: number[][]) => a.map(pt).join(' ')
const W = 22
const DX0 = -12
const DX1 = 112

const SRC = {
  SONAR: { c: '#4fa3ff', n: 'SonarQube', s: 'SQ' },
  GIT: { c: '#ff9f5a', n: 'Git History', s: 'GIT' },
  ARCH: { c: '#b58cff', n: 'Architecture', s: 'ARC' },
  SATD: { c: '#f2d15c', n: 'SATD', s: 'TD' },
} as const
type SrcKey = keyof typeof SRC

/* ───────── timeline ───────── */
const T = 16.8
const KF: [number, number][] = [[0, -3], [2.4, 16], [5.0, 16], [5.9, 33], [7.4, 33], [8.2, 50], [9.6, 50], [10.6, 67], [12.6, 67], [13.4, 84], [15.2, 84], [16.8, 106]]
const BEATS = [0, 2.4, 2.9, 3.5, 4.1, 5.0, 6.0, 6.6, 8.2, 9.6, 10.6, 13.4, 15.2]
const ACTIVE = [-1, 0, 0, 0, 0, 0, 1, 1, 2, 2, 3, 4, 5]
const SEEK = [4.6, 7.2, 9.4, 12.2, 14.6]
export const refineryStages = [
  { k: '01', t: 'Evidence collection', d: 'Git history, SonarQube, architecture, and optional SATD signals attach to the same artifact' },
  { k: '02', t: 'Evidence aggregation', d: 'Signals converge and are normalized before a debt candidate is assessed' },
  { k: '03', t: 'Debt assessment', d: 'The analytical core computes risk, impact, and estimated effort from the evidence' },
  { k: '04', t: 'Prioritization', d: 'Evidence-backed candidates become ranked, actionable remediation work' },
  { k: '05', t: 'Re-analysis and verification', d: 'A later comparable analysis checks whether evidence improved after human-led remediation' },
]
const CPX = [16, 33, 50, 67, 84]
const CPN = ['EVIDENCE', 'ASSESSMENT', 'RISK · EFFORT', 'PRIORITIZATION', 'VERIFICATION']
const CPS = ['Evidence', 'Assessment', 'Risk · Effort', 'Priority', 'Verification']
const PLAQ = ['EVIDENCE', 'ASSESS', 'RISK·EFFORT', 'PRIORITY', 'VERIFY']

const ease = (u: number) => (u < 0.5 ? 2 * u * u : 1 - 2 * (1 - u) * (1 - u))
const sm = (a: number, b: number, x: number) => {
  const u = Math.min(1, Math.max(0, (x - a) / (b - a)))
  return u * u * (3 - 2 * u)
}
function xAt(t: number) {
  for (let i = 1; i < KF.length; i++) {
    if (t <= KF[i][0]) {
      const [t0, x0] = KF[i - 1]
      const [t1, x1] = KF[i]
      return x0 + (x1 - x0) * ease((t - t0) / (t1 - t0))
    }
  }
  return KF[KF.length - 1][1]
}
const beatAt = (t: number) => {
  let b = 0
  for (let i = 0; i < BEATS.length; i++) if (t >= BEATS[i]) b = i
  return b
}
const stateOf = (i: number, beat: number) => {
  const a = ACTIVE[beat]
  return i < a ? 'done' : i === a ? 'active' : 'pending'
}

const STATUS: ({ t: string; ok?: boolean } | null)[] = [null, null, null, null, null, null, null, null, { t: 'SCORING RISK·IMPACT·EFFORT' }, { t: 'ASSESSED · RISK SCORED' }, { t: 'PRIORITY P1 · #1 OF 35' }, { t: '✓ HEALTHIER CODE', ok: true }, { t: '✓ HEALTHIER CODE', ok: true }]
const LIVE = [
  'A source module enters the intake dock',
  'Checkpoint 1, evidence: SonarQube and Git history signals attach to the module',
  'Checkpoint 1, evidence: high complexity found',
  'Checkpoint 1, evidence: high churn found',
  'Checkpoint 1, evidence: bug history found',
  'Evidence collected',
  'Checkpoint 2, assessment: an architecture cycle is found',
  'Checkpoint 2, assessment: a self-admitted debt comment is found',
  'Checkpoint 3, analysis core: evidence is aggregated and risk, impact and effort are scored',
  'Assessment complete',
  'Checkpoint 4, prioritization: the item ranks first',
  'Checkpoint 5, verification: healthier code confirmed on re-analysis',
  'Module released',
]
const CHIPS: { src: SrcKey; label: string; start: number; x: number; y: number }[] = [
  { src: 'SONAR', label: 'HIGH COMPLEXITY', start: 2, x: -212, y: -172 },
  { src: 'GIT', label: 'HIGH CHURN', start: 3, x: -86, y: -172 },
  { src: 'SONAR', label: 'BUG', start: 4, x: -212, y: -196 },
  { src: 'ARCH', label: 'ARCHITECTURE CYCLE', start: 6, x: -151, y: -196 },
  { src: 'SATD', label: 'SATD', start: 7, x: -212, y: -220 },
]

/* ───────── hooks ───────── */
function useMedia(q: string) {
  const [m, setM] = useState(() => typeof window !== 'undefined' && window.matchMedia(q).matches)
  useEffect(() => {
    const mq = window.matchMedia(q)
    const f = () => setM(mq.matches)
    f()
    mq.addEventListener('change', f)
    return () => mq.removeEventListener('change', f)
  }, [q])
  return m
}

type Sub = (fn: (t: number) => void) => () => void
type Clock = { beat: number; playing: boolean; toggle: () => void; seek: (i: number) => void; sub: Sub; rootRef: React.RefObject<HTMLDivElement | null> }

function useClock(fixedStage?: number): Clock {
  const reduced = useMedia('(prefers-reduced-motion: reduce)')
  const start = fixedStage !== undefined ? SEEK[fixedStage] : reduced ? SEEK[4] : 0
  const st = useRef({ t: start, subs: new Set<(t: number) => void>(), vis: true })
  const [beat, setBeat] = useState(beatAt(start))
  const [playing, setPlaying] = useState(!reduced && fixedStage === undefined)
  const playRef = useRef(playing)
  playRef.current = playing
  const beatRef = useRef(beat)
  const rootRef = useRef<HTMLDivElement>(null)
  const emit = useRef(() => {})
  emit.current = () => {
    const s = st.current
    s.subs.forEach((f) => f(s.t))
    const b = beatAt(s.t)
    if (b !== beatRef.current) {
      beatRef.current = b
      setBeat(b)
    }
  }
  useEffect(() => { if (fixedStage !== undefined) { st.current.t = SEEK[fixedStage]; setPlaying(false); emit.current() } else setPlaying(!reduced) }, [fixedStage, reduced])
  useEffect(() => {
    emit.current()
    let raf = 0
    let last = performance.now()
    const frame = (now: number) => {
      const dt = Math.min(0.05, (now - last) / 1000)
      last = now
      const s = st.current
      if (playRef.current && s.vis && !document.hidden) {
        s.t = (s.t + dt) % T
        emit.current()
      }
      raf = requestAnimationFrame(frame)
    }
    if (fixedStage === undefined) raf = requestAnimationFrame(frame)
    const io = new IntersectionObserver(([e]) => {
      st.current.vis = e.isIntersecting
    })
    if (rootRef.current) io.observe(rootRef.current)
    return () => {
      cancelAnimationFrame(raf)
      io.disconnect()
    }
  }, [])
  const sub = useCallback<Sub>((fn) => {
    const s = st.current
    s.subs.add(fn)
    fn(s.t)
    return () => {
      s.subs.delete(fn)
    }
  }, [])
  const seek = useCallback((i: number) => {
    st.current.t = SEEK[i]
    setPlaying(false)
    emit.current()
  }, [])
  const toggle = useCallback(() => setPlaying((p) => !p), [])
  return { beat, playing, toggle, seek, sub, rootRef }
}

/* ───────── drawing primitives ───────── */
function Poly({ p, ...r }: { p: number[][] } & Omit<SVGProps<SVGPolygonElement>, 'points'>) {
  return <polygon points={pts(p)} {...r} />
}

type BoxP = { x0: number; x1: number; y0: number; y1: number; z0: number; z1: number; top?: string; front?: string; side?: string; stroke?: string; sw?: number }
function Box({ x0, x1, y0, y1, z0, z1, top = 'url(#hbTop)', front = 'url(#hbFront)', side = 'url(#hbSide)', stroke = 'rgba(191,168,223,.3)', sw = 0.8 }: BoxP) {
  return (
    <g strokeLinejoin="round">
      <Poly p={[[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]]} fill={top} stroke={stroke} strokeWidth={sw} />
      <Poly p={[[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]]} fill={front} stroke={stroke} strokeWidth={sw} />
      <Poly p={[[x0, y0, z0], [x0, y1, z0], [x0, y1, z1], [x0, y0, z1]]} fill={side} stroke={stroke} strokeWidth={sw} />
    </g>
  )
}

function Plaque({ xc, text, w = 18, y = W, z = -0.6 }: { xc: number; text: string; w?: number; y?: number; z?: number }) {
  const [px, py] = P(xc - w / 2, y, z)
  return (
    <g transform={`matrix(${CA.toFixed(4)} ${(-SA).toFixed(4)} 0 1 ${px.toFixed(1)} ${py.toFixed(1)})`}>
      <rect width={w * S} height="15" rx="3" fill="#120b22" stroke="#5a3f8c" />
      <text x="6" y="10.8" fontSize="8.6" className="mono" fill="#bfa8df" letterSpacing=".5">{text}</text>
    </g>
  )
}

function Defs() {
  return (
    <defs>
      <linearGradient id="hbTop" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#3f3262" /><stop offset="1" stopColor="#241b3d" /></linearGradient>
      <linearGradient id="hbFront" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#2d2349" /><stop offset="1" stopColor="#120c22" /></linearGradient>
      <linearGradient id="hbSide" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#1f1736" /><stop offset="1" stopColor="#0d0818" /></linearGradient>
      <linearGradient id="hbBadTop" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#47293a" /><stop offset="1" stopColor="#2b1a27" /></linearGradient>
      <linearGradient id="hbBadFront" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#35202c" /><stop offset="1" stopColor="#1a0f18" /></linearGradient>
      <linearGradient id="hbBadSide" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#25151d" /><stop offset="1" stopColor="#120a10" /></linearGradient>
      <linearGradient id="hbGoodTop" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#7556b0" /><stop offset="1" stopColor="#442f75" /></linearGradient>
      <linearGradient id="hbGoodFront" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#4d3585" /><stop offset="1" stopColor="#24164a" /></linearGradient>
      <linearGradient id="hbGoodSide" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#2f2056" /><stop offset="1" stopColor="#170e2e" /></linearGradient>
      <linearGradient id="hbStripOn" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#DED1F2" /><stop offset=".5" stopColor="#906CC3" /><stop offset="1" stopColor="#511B9D" /></linearGradient>
      <linearGradient id="hbPortal" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#bfa8df" stopOpacity="0" /><stop offset=".5" stopColor="#bfa8df" stopOpacity=".26" /><stop offset="1" stopColor="#bfa8df" stopOpacity="0" /></linearGradient>
      <linearGradient id="hbScan" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#DED1F2" stopOpacity="0" /><stop offset=".5" stopColor="#bfa8df" stopOpacity=".5" /><stop offset="1" stopColor="#DED1F2" stopOpacity="0" /></linearGradient>
      <linearGradient id="hbBeam" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stopColor="#DED1F2" stopOpacity=".7" /><stop offset="1" stopColor="#906cc3" stopOpacity="0" /></linearGradient>
      <radialGradient id="hbOrb"><stop offset="0" stopColor="#fff" /><stop offset=".35" stopColor="#DED1F2" /><stop offset="1" stopColor="#906cc3" stopOpacity="0" /></radialGradient>
      <radialGradient id="hbFloor"><stop offset="0" stopColor="#906cc3" stopOpacity=".6" /><stop offset="1" stopColor="#511b9d" stopOpacity="0" /></radialGradient>
      <radialGradient id="hbGlowCore"><stop offset="0" stopColor="#7043b0" stopOpacity=".42" /><stop offset="1" stopColor="#511b9d" stopOpacity="0" /></radialGradient>
      <radialGradient id="hbGlowBad"><stop offset="0" stopColor="#ff6b81" stopOpacity=".16" /><stop offset="1" stopColor="#ff6b81" stopOpacity="0" /></radialGradient>
      <radialGradient id="hbGlowGood"><stop offset="0" stopColor="#4fd8a4" stopOpacity=".16" /><stop offset="1" stopColor="#4fd8a4" stopOpacity="0" /></radialGradient>
      <radialGradient id="hbFadeG" gradientUnits="userSpaceOnUse" cx="400" cy="480" r="340"><stop offset="0" stopColor="#fff" /><stop offset="1" stopColor="#000" /></radialGradient>
      <mask id="hbFade"><rect width="760" height="700" fill="url(#hbFadeG)" /></mask>
      <filter id="hbBlur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4" /></filter>
    </defs>
  )
}

/* ───────── static scene layers ───────── */
const Backdrop = memo(function Backdrop({ detail }: { detail: boolean }) {
  const gz = -28
  const gx: string[] = []
  for (let x = -20; x <= 130; x += 10) gx.push(`M${pt([x, -30, gz])}L${pt([x, 48, gz])}`)
  for (let y = -30; y <= 48; y += 10) gx.push(`M${pt([-20, y, gz])}L${pt([130, y, gz])}`)
  return (
    <g>
      <ellipse cx="390" cy="260" rx="300" ry="230" fill="url(#hbGlowCore)" />
      <g mask="url(#hbFade)"><path d={gx.join('')} stroke="#906cc3" strokeOpacity=".28" strokeWidth=".8" fill="none" /></g>
      {detail && (
        <g opacity=".42">
          <Box x0={80} x1={86} y0={-22} y1={-15} z0={-28} z1={6} stroke="rgba(191,168,223,.35)" />
          <Box x0={88} x1={94} y0={-26} y1={-19} z0={-28} z1={8} stroke="rgba(191,168,223,.35)" />
          <Box x0={96} x1={102} y0={-30} y1={-22} z0={-28} z1={13} stroke="rgba(191,168,223,.35)" />
          <Box x0={104} x1={111} y0={-24} y1={-16} z0={-28} z1={3} stroke="rgba(191,168,223,.35)" />
          <path d={`M${pt([83, -18.5, 6])}L${pt([91, -22.5, 8])}L${pt([99, -26, 13])}L${pt([107.5, -20, 3])}`} stroke="#bfa8df" strokeOpacity=".5" fill="none" strokeDasharray="3 4" />
        </g>
      )}
    </g>
  )
})

function Glows({ beat }: { beat: number }) {
  return (
    <g>
      <ellipse cx="130" cy="400" rx="190" ry="120" fill="url(#hbGlowBad)" style={{ opacity: beat < 9 ? 1 : 0, transition: 'opacity 1.4s' }} />
      <ellipse cx="620" cy="250" rx="180" ry="130" fill="url(#hbGlowGood)" style={{ opacity: beat >= 10 ? 1 : 0.2, transition: 'opacity 1.4s' }} />
    </g>
  )
}

const Pillars = memo(function Pillars({ detail }: { detail: boolean }) {
  const gz = -28
  const xs = detail ? [4, 26, 74, 98] : [14, 86]
  return (
    <g>
      <Box x0={44} x1={56} y0={3} y1={19} z0={gz} z1={-5} stroke="rgba(191,168,223,.22)" />
      {xs.map((x) => (
        <g key={`b${x}`}>
          <Box x0={x - 2.4} x1={x + 2.4} y0={0.6} y1={3.6} z0={gz} z1={gz + 1.5} stroke="rgba(191,168,223,.2)" />
          <Box x0={x - 1.3} x1={x + 1.3} y0={1} y1={3.4} z0={gz + 1.5} z1={-5} />
        </g>
      ))}
      {detail && xs.map((x) => (
        <path key={`x${x}`} d={`M${pt([x, 2.2, -8])}L${pt([x, W - 2.2, -22])}M${pt([x, 2.2, -22])}L${pt([x, W - 2.2, -8])}`} stroke="rgba(191,168,223,.2)" fill="none" />
      ))}
      {xs.map((x) => (
        <g key={`f${x}`}>
          <Box x0={x - 2.4} x1={x + 2.4} y0={W - 3.6} y1={W - 0.6} z0={gz} z1={gz + 1.5} stroke="rgba(191,168,223,.2)" />
          <Box x0={x - 1.3} x1={x + 1.3} y0={W - 3.4} y1={W - 1} z0={gz + 1.5} z1={-5} />
          <Box x0={x - 1.7} x1={x + 1.7} y0={W - 3.8} y1={W - 0.6} z0={-14.6} z1={-13.4} stroke="#906cc3" sw={1} />
        </g>
      ))}
    </g>
  )
})

const Deck = memo(function Deck({ detail }: { detail: boolean }) {
  const ticks: string[] = []
  for (let x = DX0 + 4; x < DX1; x += 4) ticks.push(`M${pt([x, 0, 0])}L${pt([x, W, 0])}`)
  const truss: string[] = []
  for (let x = DX0 + 2; x < DX1 - 2; x += 5) truss.push(`M${pt([x, W, -0.6])}L${pt([x + 2.5, W, -4.4])}L${pt([x + 5, W, -0.6])}`)
  return (
    <g>
      <Box x0={DX0} x1={DX1} y0={0} y1={W} z0={-5} z1={0} />
      {detail && <path d={truss.join('')} stroke="rgba(191,168,223,.22)" fill="none" strokeWidth=".9" />}
      <path d={ticks.join('')} stroke="rgba(191,168,223,.1)" strokeWidth=".8" fill="none" />
      <Poly p={[[DX0, 7, 0], [DX1, 7, 0], [DX1, 15, 0], [DX0, 15, 0]]} fill="rgba(16,5,31,.55)" />
      <path d={`M${pt([DX0, 7, 0])}L${pt([DX1, 7, 0])}M${pt([DX0, 15, 0])}L${pt([DX1, 15, 0])}`} stroke="rgba(144,108,195,.5)" strokeWidth="1" fill="none" />
      <path d={`M${pt([DX0, 11, 0])}L${pt([DX1, 11, 0])}`} stroke="#906cc3" strokeOpacity=".7" strokeWidth="1.4" fill="none" className="flow" />
      <path d={`M${pt([DX0, 0, 0])}L${pt([DX1, 0, 0])}M${pt([DX0, W, 0])}L${pt([DX1, W, 0])}`} stroke="#bfa8df" strokeOpacity=".65" strokeWidth="1.2" fill="none" />
      <Plaque xc={-4} w={14} text="INTAKE" />
      <Plaque xc={104} w={14} text="OUTPUT" />
      {CPX.map((x, i) => i !== 2 && <Plaque key={x} xc={x} text={`0${i + 1} ${PLAQ[i]}`} />)}
      <Plaque xc={50} y={25.5} z={-0.4} text="03 RISK·EFFORT" />
    </g>
  )
})

const Docks = memo(function Docks() {
  return (
    <g>
      <g transform="rotate(-5 60 330)">
        <Box x0={-10} x1={-6} y0={2} y1={7} z0={0} z1={3} top="url(#hbBadTop)" front="url(#hbBadFront)" side="url(#hbBadSide)" stroke="rgba(255,107,129,.6)" />
      </g>
      <g transform="rotate(4 80 310)">
        <Box x0={-7} x1={-3} y0={16} y1={20.5} z0={0} z1={2.4} top="url(#hbBadTop)" front="url(#hbBadFront)" side="url(#hbBadSide)" stroke="rgba(255,159,90,.6)" />
      </g>
      <Box x0={98} x1={102} y0={2} y1={7} z0={0} z1={3} top="url(#hbGoodTop)" front="url(#hbGoodFront)" side="url(#hbGoodSide)" stroke="rgba(191,168,223,.8)" />
      <Box x0={98} x1={102} y0={2} y1={7} z0={3} z1={5.6} top="url(#hbGoodTop)" front="url(#hbGoodFront)" side="url(#hbGoodSide)" stroke="rgba(191,168,223,.8)" />
      <Box x0={101} x1={105} y0={16} y1={20.5} z0={0} z1={2.6} top="url(#hbGoodTop)" front="url(#hbGoodFront)" side="url(#hbGoodSide)" stroke="rgba(79,216,164,.7)" />
    </g>
  )
})

function Rail({ y, skip, detail, glow }: { y: number; skip: [number, number]; detail: boolean; glow?: boolean }) {
  const d: string[] = []
  const posts: string[] = []
  for (let x = DX0 + 2; x < DX1; x += 6) if (x < skip[0] || x > skip[1]) posts.push(`M${pt([x, y, 0])}L${pt([x, y, 3.4])}`)
  d.push(`M${pt([DX0, y, 3.4])}L${pt([skip[0], y, 3.4])}M${pt([skip[1], y, 3.4])}L${pt([DX1, y, 3.4])}`)
  d.push(`M${pt([DX0, y, 1.7])}L${pt([skip[0], y, 1.7])}M${pt([skip[1], y, 1.7])}L${pt([DX1, y, 1.7])}`)
  return (
    <g fill="none">
      {detail && <path d={posts.join('')} stroke="rgba(191,168,223,.45)" strokeWidth="1" />}
      <path d={d[0]} stroke={glow ? '#906cc3' : 'rgba(191,168,223,.55)'} strokeWidth="1.1" />
      {detail && <path d={d[1]} stroke="rgba(191,168,223,.28)" strokeWidth=".8" />}
    </g>
  )
}

/* ───────── checkpoint markers ───────── */
function Badge({ i, beat, x, y, side }: { i: number; beat: number; x: number; y: number; side?: boolean }) {
  const st = stateOf(i, beat)
  const on = st === 'active'
  const done = st === 'done'
  const lbl = CPN[i]
  const lw = lbl.length * 6.1 + 18
  return (
    <g transform={`translate(${x.toFixed(1)},${y.toFixed(1)})`}>
      {on && <circle r="9" fill="none" stroke="#DED1F2" className="pulse-ring" />}
      <circle r="9.5" fill={on ? '#7043b0' : done ? '#31105e' : '#150d28'} stroke={on ? '#DED1F2' : done ? '#906cc3' : '#4a3578'} strokeWidth="1.3" style={{ transition: 'all .4s' }} />
      <text y="3.4" textAnchor="middle" fontSize="9.5" fontWeight="800" className="mono" fill={on ? '#fff' : done ? '#DED1F2' : '#8f7bb3'}>{done ? '✓' : String(i + 1).padStart(2, '0')}</text>
      <g style={{ opacity: on ? 1 : 0, transition: 'opacity .5s' }}>
        <rect x={side ? 15 : -lw / 2} y={side ? -9.5 : -34} width={lw} height="19" rx="9.5" fill="rgba(24,8,47,.92)" stroke="#bfa8df" strokeOpacity=".7" />
        <text x={side ? 15 + lw / 2 : 0} y={side ? 3.4 : -21.6} textAnchor="middle" fontSize="9" fontWeight="700" className="mono" fill="#f3effa" letterSpacing=".8">{lbl}</text>
      </g>
    </g>
  )
}

const GH = 19
function GantryBack({ i, beat, detail }: { i: number; beat: number; detail: boolean }) {
  const xc = CPX[i]
  const st = stateOf(i, beat)
  const on = st === 'active'
  const done = st === 'done'
  const x0 = xc - 0.8
  const x1 = xc + 0.8
  const strip = [[x0, -0.6, GH + 0.5], [x0, W + 0.6, GH + 0.5], [x0, W + 0.6, GH + 2.1], [x0, -0.6, GH + 2.1]]
  const [bx, by] = P(xc, 11, GH + 5.8)
  return (
    <g>
      <Poly p={[[xc - 2.4, 0, 0.05], [xc + 2.4, 0, 0.05], [xc + 2.4, W, 0.05], [xc - 2.4, W, 0.05]]} fill={on ? 'rgba(191,168,223,.34)' : done ? 'rgba(144,108,195,.16)' : 'rgba(144,108,195,.05)'} stroke={on ? '#DED1F2' : 'rgba(144,108,195,.4)'} strokeWidth={on ? 1.2 : 0.8} style={{ transition: 'all .5s' }} />
      <Box x0={x0} x1={x1} y0={-1.2} y1={0.4} z0={0} z1={GH} />
      <Box x0={x0} x1={x1} y0={-1.2} y1={W + 1.2} z0={GH} z1={GH + 2.6} />
      {detail && <path d={`M${pt([x0, 0, GH])}L${pt([x0, 0, 0])}M${pt([x0, 0, GH])}L${pt([x0, 5, GH - 5])}`} stroke="rgba(191,168,223,.3)" fill="none" />}
      <Poly p={strip} fill="#bfa8df" filter="url(#hbBlur)" style={{ opacity: on ? 0.75 : 0, transition: 'opacity .5s' }} />
      <Poly p={strip} fill={on ? 'url(#hbStripOn)' : done ? '#7043b0' : '#2a1f45'} style={{ transition: 'fill .4s' }} />
      <Badge i={i} beat={beat} x={bx} y={by} />
    </g>
  )
}

function GantryFront({ i, beat }: { i: number; beat: number }) {
  const xc = CPX[i]
  const on = stateOf(i, beat) === 'active'
  return (
    <g>
      <Box x0={xc - 0.8} x1={xc + 0.8} y0={W - 0.4} y1={W + 1.2} z0={0} z1={GH} />
      <Poly p={[[xc, 0, 0], [xc, W, 0], [xc, W, GH], [xc, 0, GH]]} fill="url(#hbPortal)" style={{ opacity: on ? 1 : 0, transition: 'opacity .6s' }} />
    </g>
  )
}

/* ───────── analysis core ───────── */
function CoreBack({ beat }: { beat: number }) {
  const on = beat === 8 || beat === 9
  return (
    <g>
      <Box x0={37} x1={63} y0={-3.5} y1={25.5} z0={-5} z1={1.5} />
      <ellipse cx={P(50, 11, 1.6)[0]} cy={P(50, 11, 1.6)[1]} rx="96" ry="38" fill="url(#hbFloor)" style={{ opacity: on ? 1 : 0.3, transition: 'opacity .8s' }} />
      {[44, 50, 56].map((x) => (
        <Poly key={x} p={[[x, 0, 1.5], [x, W, 1.5], [x, W, 24], [x, 0, 24]]} fill="none" stroke="#bfa8df" strokeOpacity={on ? 0.75 : 0.32} strokeWidth="1" style={{ transition: 'stroke-opacity .6s' }} />
      ))}
      <Box x0={40} x1={42.6} y0={-2.6} y1={0} z0={1.5} z1={25} />
      <Box x0={57.4} x1={60} y0={-2.6} y1={0} z0={1.5} z1={25} />
    </g>
  )
}

function Turret({ on }: { on: boolean }) {
  const [cx, cy] = P(50, 11, 30)
  const E = (r: number, dz: number) => ({ cx, cy: cy - dz * S, rx: r * S * 1.02, ry: r * S * 0.58 })
  const base = E(9.4, 0)
  const orbY = cy - 10 * S
  return (
    <g>
      <ellipse {...E(11, 1)} fill="#bfa8df" filter="url(#hbBlur)" style={{ opacity: on ? 0.5 : 0.12, transition: 'opacity .8s' }} />
      <path d={`M${cx - base.rx},${cy}L${cx - base.rx},${cy + 9}A${base.rx},${base.ry} 0 0 0 ${cx + base.rx},${cy + 9}L${cx + base.rx},${cy}Z`} fill="url(#hbFront)" stroke="rgba(191,168,223,.35)" />
      <ellipse {...base} fill="url(#hbTop)" stroke="#bfa8df" strokeOpacity=".7" />
      <ellipse {...E(7.6, 2.5)} fill="none" stroke="#bfa8df" strokeWidth="2.2" strokeDasharray="18 8" className="hb-spin" />
      <ellipse {...E(5.6, 5)} fill="none" stroke="#DED1F2" strokeWidth="1.6" strokeDasharray="6 6" className="hb-spin-r" />
      <ellipse {...E(3.4, 7.5)} fill="none" stroke="#906cc3" strokeWidth="1.2" />
      <path d={`M${cx - base.rx * 0.74},${cy + base.ry * 0.68}V${cy - 7.5 * S}M${cx + base.rx * 0.74},${cy + base.ry * 0.68}V${cy - 7.5 * S}`} stroke="rgba(191,168,223,.4)" fill="none" />
      <polygon points={`${cx - 9},${orbY} ${cx + 9},${orbY} ${cx + 3},${cy - 48 * S + 150} ${cx - 3},${cy - 48 * S + 150}`} fill="url(#hbBeam)" style={{ opacity: on ? 1 : 0.5, transition: 'opacity .8s' }} />
      <circle cx={cx} cy={orbY} r="18" fill="url(#hbOrb)" opacity={on ? 0.85 : 0.45} style={{ transition: 'opacity .8s' }} />
      <circle cx={cx} cy={orbY} r="6" fill="#fff" opacity=".92" />
    </g>
  )
}

function CoreFront({ beat }: { beat: number }) {
  const on = beat === 8 || beat === 9
  const st = stateOf(2, beat)
  const [bx, by] = P(50, 11, 50)
  const strip = [[38.5, -2.8, 26], [38.5, W + 2.8, 26], [38.5, W + 2.8, 28.6], [38.5, -2.8, 28.6]]
  return (
    <g>
      <Box x0={40} x1={42.6} y0={W} y1={W + 2.6} z0={1.5} z1={25} />
      <Box x0={57.4} x1={60} y0={W} y1={W + 2.6} z0={1.5} z1={25} />
      <g className="hb-scan" style={{ opacity: on ? 1 : 0.28, transition: 'opacity .6s' }}>
        <Poly p={[[42, 0, 1.5], [42, W, 1.5], [42, W, 24], [42, 0, 24]]} fill="url(#hbScan)" stroke="#DED1F2" strokeOpacity=".9" strokeWidth="1.2" />
      </g>
      <Box x0={38.5} x1={61.5} y0={-3.8} y1={W + 3.8} z0={25} z1={30} />
      <Poly p={strip} fill="#bfa8df" filter="url(#hbBlur)" style={{ opacity: st === 'active' ? 0.75 : 0, transition: 'opacity .5s' }} />
      <Poly p={strip} fill={st === 'active' ? 'url(#hbStripOn)' : st === 'done' ? '#7043b0' : '#2a1f45'} style={{ transition: 'fill .4s' }} />
      <Turret on={on} />
      <Badge i={2} beat={beat} x={bx} y={by} side />
    </g>
  )
}

/* ───────── software artifacts ───────── */
const BAD_ROWS: [number, number, string][] = [[-3, 2.2, '#ff6b81'], [-2.2, 3.6, '#bda9d9'], [-3, 1.4, '#ff9f5a'], [-1.4, 4.4, '#bda9d9'], [-2.6, 2.8, '#ff6b81'], [-3, 3.4, '#bda9d9']]
const GOOD_ROWS: [number, number, string][] = [[-2.8, 3.6, '#DED1F2'], [-1.9, 2.6, '#906cc3'], [-1.9, 3.2, '#906cc3'], [-2.8, 4.4, '#DED1F2'], [-1.9, 2.2, '#906cc3'], [-2.8, 3]].map(([a, b, c], i) => [a as number, b as number, (c as string | undefined) ?? (i % 2 ? '#906cc3' : '#DED1F2')]) as [number, number, string][]
const ZT = 8.5

function Rows({ rows }: { rows: [number, number, string][] }) {
  return (
    <>
      {rows.map(([x, l, c], i) => {
        const y = 7.2 + i * 1.5
        return <Poly key={i} p={[[x, y, ZT + 0.02], [x + l, y, ZT + 0.02], [x + l, y + 0.7, ZT + 0.02], [x, y + 0.7, ZT + 0.02]]} fill={c} opacity=".92" />
      })}
    </>
  )
}

const Mod = memo(function Mod({ sub, off = 0, dim }: { sub: Sub; off?: number; dim?: boolean }) {
  const root = useRef<SVGGElement>(null)
  const bad = useRef<SVGGElement>(null)
  const good = useRef<SVGGElement>(null)
  useEffect(
    () =>
      sub((t) => {
        const tt = (t + off) % T
        const x = xAt(tt)
        const op = sm(-3, 5, x) * (1 - sm(96, 106, x))
        const g = sm(8.6, 9.2, tt)
        if (!root.current || !bad.current || !good.current) return
        root.current.style.transform = `translate(${(x * EX[0]).toFixed(1)}px,${(x * EX[1]).toFixed(1)}px)`
        root.current.style.opacity = String(op * (dim ? 0.55 : 1))
        bad.current.style.opacity = String(1 - g)
        good.current.style.opacity = String(g)
      }),
    [sub, off, dim],
  )
  const [wx, wy] = P(3.6, 6, ZT)
  return (
    <g ref={root} style={{ opacity: 0 }}>
      <Poly p={[[-4.5, 5, 0], [4.5, 5, 0], [4.5, 17, 0], [-4.5, 17, 0]]} fill="rgba(0,0,0,.4)" />
      <g className="hb-bob">
        <g ref={bad}>
          <g className="hb-jit" opacity=".55">
            <Poly p={[[-3.1, 6.6, ZT + 0.8], [4.1, 6.6, ZT + 0.8], [4.1, 16.6, ZT + 0.8], [-3.1, 16.6, ZT + 0.8]]} fill="none" stroke="#ff6b81" strokeDasharray="3 2" />
          </g>
          <Box x0={-3.6} x1={3.6} y0={6} y1={16} z0={4} z1={ZT} top="url(#hbBadTop)" front="url(#hbBadFront)" side="url(#hbBadSide)" stroke="rgba(255,107,129,.85)" sw={1} />
          <Rows rows={BAD_ROWS} />
          <circle cx={wx} cy={wy} r="3" fill="#ff6b81" className="hb-blink" />
        </g>
        <g ref={good}>
          <Box x0={-3.6} x1={3.6} y0={6} y1={16} z0={4} z1={ZT} top="url(#hbGoodTop)" front="url(#hbGoodFront)" side="url(#hbGoodSide)" stroke="rgba(222,209,242,.95)" sw={1} />
          <Rows rows={GOOD_ROWS} />
          <circle cx={wx} cy={wy} r="3" fill="#4fd8a4" />
        </g>
      </g>
    </g>
  )
})

function Chip({ src, label, show, x, y, collapse }: { src: SrcKey; label: string; show: boolean; x: number; y: number; collapse: boolean }) {
  const c = SRC[src].c
  const w = 40 + label.length * 5.5
  return (
    <g transform={`translate(${x},${y})`}>
      <g style={{ opacity: show ? 1 : 0, transform: show ? 'translate(0px,0px)' : collapse ? 'translate(110px,130px)' : 'translate(0px,8px)', transition: 'opacity .5s, transform .65s cubic-bezier(.3,.7,.2,1)' }}>
        <rect width={w} height="20" rx="10" fill="rgba(24,8,47,.86)" stroke={c} strokeOpacity=".85" />
        <path d={`M10 1.2H${w - 10}`} stroke="rgba(255,255,255,.28)" />
        <rect x="3" y="3" width="25" height="14" rx="7" fill={c} fillOpacity=".22" />
        <text x="15.5" y="13" textAnchor="middle" fontSize="7.5" fontWeight="700" className="mono" fill={c}>{SRC[src].s}</text>
        <text x="34" y="13.6" fontSize="9" fontWeight="700" className="mono" fill="#f3effa" letterSpacing=".3">{label}</text>
      </g>
    </g>
  )
}

function Overlay({ sub, beat }: { sub: Sub; beat: number }) {
  const root = useRef<SVGGElement>(null)
  useEffect(
    () =>
      sub((t) => {
        const x = xAt(t)
        if (!root.current) return
        root.current.style.transform = `translate(${(x * EX[0]).toFixed(1)}px,${(x * EX[1]).toFixed(1)}px)`
        root.current.style.opacity = String(sm(-3, 5, x) * (1 - sm(96, 106, x)))
      }),
    [sub],
  )
  const [ox, oy] = P(0, 11, 9)
  const stat = STATUS[beat]
  const collapse = beat >= 8
  const anyChip = beat >= 2 && beat < 8
  const sw = stat ? 28 + stat.t.length * 5.6 : 0
  return (
    <g ref={root} style={{ opacity: 0 }}>
      <g transform={`translate(${ox.toFixed(1)},${oy.toFixed(1)})`}>
        <path d="M0,-42C0,-100 -60,-118 -60,-168" stroke="#bfa8df" strokeOpacity=".45" strokeDasharray="2 4" fill="none" style={{ opacity: anyChip ? 1 : 0, transition: 'opacity .5s' }} />
        {CHIPS.map((c) => (
          <Chip key={c.label} src={c.src} label={c.label} x={c.x} y={c.y} show={beat >= c.start && beat < 8} collapse={collapse} />
        ))}
        <g transform="translate(0,-30)" style={{ opacity: beat >= 1 ? 1 : 0, transition: 'opacity .6s' }}>
          <rect x="-64" y="-9" width="128" height="18" rx="9" fill="rgba(24,8,47,.88)" stroke="#bfa8df" strokeOpacity=".55" />
          <circle cx="-52" cy="0" r="3" fill={beat >= 9 ? '#4fd8a4' : '#ff6b81'} style={{ transition: 'fill .6s' }} />
          <text x="6" y="3.6" textAnchor="middle" fontSize="10" fontWeight="600" className="mono" fill="#f3effa">PaymentService.java</text>
        </g>
        {stat && (
          <g transform="translate(46,-60)">
            <g key={beat} className="fade-up">
              <rect width={sw} height="22" rx="11" fill="rgba(24,8,47,.9)" stroke={stat.ok ? '#4fd8a4' : '#bfa8df'} strokeOpacity=".9" />
              <path d={`M11 1.2H${sw - 11}`} stroke="rgba(255,255,255,.26)" />
              <text x={sw / 2} y="14.8" textAnchor="middle" fontSize="9.5" fontWeight="700" className="mono" fill={stat.ok ? '#4fd8a4' : '#f3effa'} letterSpacing=".4">{stat.t}</text>
            </g>
          </g>
        )}
      </g>
    </g>
  )
}

/* ───────── evidence sources ───────── */
const SRC_AT: Record<SrcKey, [number, number, number]> = { SONAR: [-4, -6, 22], GIT: [18, -16, 42], ARCH: [36, -14, 38], SATD: [52, -12, 36] }
const T1 = P(16, 11, 7)
const T2 = P(33, 11, 7)
const TC = P(50, 11, 40)

function curve(f: number[], t: number[]) {
  const dx = t[0] - f[0]
  const dy = t[1] - f[1]
  return `M${f[0].toFixed(1)},${f[1].toFixed(1)}C${(f[0] + dx * 0.25).toFixed(1)},${(f[1] + Math.max(30, dy * 0.6)).toFixed(1)} ${(t[0] - dx * 0.15).toFixed(1)},${(t[1] - Math.max(30, dy * 0.4)).toFixed(1)} ${t[0].toFixed(1)},${t[1].toFixed(1)}`
}

function Sources({ beat }: { beat: number }) {
  const rules: Record<SrcKey, { a: boolean; tgt: number[]; core: boolean }> = {
    SONAR: { a: beat >= 2 && beat <= 4, tgt: T1, core: beat === 8 },
    GIT: { a: beat >= 3 && beat <= 4, tgt: T1, core: beat === 8 },
    ARCH: { a: beat >= 6 && beat <= 7, tgt: T2, core: beat === 8 },
    SATD: { a: beat === 7, tgt: T2, core: beat === 8 },
  }
  return (
    <g>
      {(Object.keys(SRC) as SrcKey[]).map((k) => {
        const [x, y, z] = SRC_AT[k]
        const [fx, fy] = P(x, y, z + 1.2)
        const c = SRC[k].c
        const r = rules[k]
        const on = r.a || r.core
        const lw = SRC[k].n.length * 5.9 + 24
        return (
          <g key={k}>
            <path d={`M${pt([x, y, z])}L${pt([x, y, -28])}`} stroke={c} strokeOpacity=".22" strokeDasharray="2 5" fill="none" />
            <path d={curve([fx, fy], r.tgt)} stroke={c} strokeOpacity=".16" strokeDasharray="2 6" fill="none" />
            {[{ on: r.a, tgt: r.tgt }, { on: r.core, tgt: TC }].map((s, i) => (
              <g key={i} style={{ opacity: s.on ? 1 : 0, transition: 'opacity .6s' }}>
                <path d={curve([fx, fy], s.tgt)} stroke={c} strokeOpacity=".22" strokeWidth="5" fill="none" />
                <path d={curve([fx, fy], s.tgt)} stroke={c} strokeWidth="1.8" fill="none" className="flow" />
                <circle cx={s.tgt[0]} cy={s.tgt[1]} r="4" fill={c} />
                <circle cx={s.tgt[0]} cy={s.tgt[1]} r="5" fill="none" stroke={c} className="pulse-ring" />
              </g>
            ))}
            <circle cx={fx} cy={fy} r="13" fill={c} filter="url(#hbBlur)" style={{ opacity: on ? 0.7 : 0.12, transition: 'opacity .5s' }} />
            <Box x0={x - 2.2} x1={x + 2.2} y0={y - 2.2} y1={y + 2.2} z0={z - 1.2} z1={z + 1.2} top={c} front="#1b1330" side="#120b22" stroke={c} sw={1} />
            <g transform={`translate(${fx.toFixed(1)},${(fy - 24).toFixed(1)})`}>
              <rect x={-lw / 2} y="-9" width={lw} height="18" rx="9" fill="rgba(24,8,47,.86)" stroke={c} strokeOpacity={on ? 1 : 0.5} style={{ transition: 'stroke-opacity .5s' }} />
              <circle cx={-lw / 2 + 10} cy="0" r="3" fill={c} />
              <text x="6" y="3.4" textAnchor="middle" fontSize="9.5" fontWeight="600" className="mono" fill="#f3effa">{SRC[k].n}</text>
            </g>
          </g>
        )
      })}
    </g>
  )
}

/* ───────── HUD ───────── */
function Tile({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="hb-glass min-w-[88px] px-3 py-2">
      <div className="mono text-[9px] font-semibold tracking-[.16em] text-[#bfa8df]">{label}</div>
      <div className="mono mt-0.5 whitespace-nowrap text-[11.5px] font-bold leading-tight">{children}</div>
    </div>
  )
}
const Crit = ({ children }: { children: ReactNode }) => <span style={{ color: '#ff6b81' }}>{children}</span>
const Ok = ({ children }: { children: ReactNode }) => <span style={{ color: '#4fd8a4' }}>{children}</span>
const Dim = () => <span className="text-[#8f7bb3]">—</span>

function Hud({ beat, detail }: { beat: number; detail: boolean }) {
  const issues = [0, 0, 4, 8, 12, 12, 12, 12, 12][Math.min(beat, 8)]
  return (
    <>
      <div className="pointer-events-none absolute bottom-3 left-2 flex gap-2 max-md:hidden">
        <Tile label="ISSUES">{issues === 0 ? <Dim /> : beat >= 9 ? <><Crit>12</Crit> → <Ok>4</Ok></> : <Crit>{issues}</Crit>}</Tile>
        {detail && <Tile label="ARCHITECTURE">{beat < 6 ? <Dim /> : beat >= 9 ? <><Crit>1 CYCLE</Crit> → <Ok>0</Ok></> : <Crit>1 CYCLE</Crit>}</Tile>}
      </div>
      <div className="pointer-events-none absolute bottom-3 right-2 flex gap-2 max-md:hidden">
        <Tile label="RISK">{beat >= 9 ? <><Crit>▲ HIGH</Crit> → <Ok>▼ LOW</Ok></> : <Crit>▲ HIGH</Crit>}</Tile>
        {detail && <Tile label="EFFORT">{beat >= 8 ? <span className="text-[#f2d15c]">◆ MEDIUM</span> : <Dim />}</Tile>}
        <Tile label="HEALTH">{beat >= 9 ? <Ok>↗ IMPROVING</Ok> : <Crit>↘ DEGRADED</Crit>}</Tile>
      </div>
    </>
  )
}

function Tracker({ clock }: { clock: Clock }) {
  const act = ACTIVE[clock.beat]
  return (
    <div className="hb-glass mt-3 flex items-center gap-2 p-1.5">
      <button className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[10px] border border-[#5a3f8c] text-[#DED1F2] transition-colors hover:bg-[#31105e]" aria-label={clock.playing ? 'Pause hero animation' : 'Play hero animation'} onClick={clock.toggle}>
        {clock.playing ? <Pause size={15} /> : <Play size={15} />}
      </button>
      <ol className="flex min-w-0 flex-1 gap-1" aria-label="Analysis checkpoints">
        {CPS.map((n, i) => {
          const on = act === i
          const done = i < act
          return (
            <li key={n} className="min-w-0 flex-1">
              <button onClick={() => clock.seek(i)} aria-current={on ? 'step' : undefined} className={cx('mono flex h-9 w-full items-center justify-center gap-1.5 rounded-[10px] border px-1.5 text-[10px] font-semibold transition-all', on ? 'border-[#DED1F2] bg-gradient-to-b from-[#7043b0] to-[#41167e] text-white' : done ? 'border-[#5a3f8c] text-[#DED1F2]' : 'border-[#3a2a5e] text-[#a692c8] hover:border-[#7043b0]')}>
                {done ? <Check size={11} /> : <span>{String(i + 1).padStart(2, '0')}</span>}
                <span className={cx('truncate', on ? 'inline' : 'hidden md:inline')}>{n}</span>
              </button>
            </li>
          )
        })}
      </ol>
    </div>
  )
}

/* ───────── scene (tablet / desktop) ───────── */
function Scene({ clock, detail }: { clock: Clock; detail: boolean }) {
  const { beat, sub } = clock
  return (
    <div className="hb-scene">
      <svg viewBox="0 0 760 666" className="block h-auto w-full" role="img" aria-label="Isometric analysis bridge: a source module passes five checkpoints (evidence, assessment, risk and effort, prioritization, verification) and leaves in a healthier state" style={{ overflow: 'visible' }}>
        <Defs />
        <Backdrop detail={detail} />
        <Glows beat={beat} />
        <Pillars detail={detail} />
        <Deck detail={detail} />
        <Docks />
        <Rail y={0.6} skip={[34, 66]} detail={detail} />
        <CoreBack beat={beat} />
        {[0, 1, 3, 4].map((i) => <GantryBack key={i} i={i} beat={beat} detail={detail} />)}
        {detail && <Mod sub={sub} off={5.6} dim />}
        {detail && <Mod sub={sub} off={11.2} dim />}
        <Mod sub={sub} />
        <Rail y={W - 0.6} skip={[34, 66]} detail={detail} glow />
        {[0, 1, 3, 4].map((i) => <GantryFront key={i} i={i} beat={beat} />)}
        <CoreFront beat={beat} />
        <Sources beat={beat} />
        <Overlay sub={sub} beat={beat} />
      </svg>
      <Hud beat={beat} detail={detail} />
    </div>
  )
}

/* ───────── mobile ───────── */
function Lite({ clock }: { clock: Clock }) {
  const { beat, sub } = clock
  const mod = useRef<HTMLDivElement>(null)
  const bad = useRef<HTMLDivElement>(null)
  const good = useRef<HTMLDivElement>(null)
  useEffect(
    () =>
      sub((t) => {
        const x = xAt(t)
        const g = sm(8.6, 9.2, t)
        if (!mod.current || !bad.current || !good.current) return
        mod.current.style.left = `${(((x + 3) / 112) * 100).toFixed(2)}%`
        mod.current.style.opacity = String(sm(-3, 5, x) * (1 - sm(96, 106, x)))
        bad.current.style.opacity = String(1 - g)
        good.current.style.opacity = String(g)
      }),
    [sub],
  )
  const chips = CHIPS.filter((c) => beat >= c.start && beat < 8)
  const stat = STATUS[beat]
  const act = ACTIVE[beat]
  return (
    <div className="hb-glass p-4">
      <div className="flex items-center justify-between">
        <span className="mono text-[10px] tracking-[.16em] text-[#bfa8df]">ANALYSIS BRIDGE</span>
        <span className="mono text-[11px] text-[#f3effa]">PaymentService.java</span>
      </div>
      <div className="relative mt-4 h-[118px]">
        <div className="absolute left-0 right-0 top-[62px] h-3 rounded-full border border-[#5a3f8c] bg-gradient-to-b from-[#3f3262] to-[#120c22]" />
        <div className="flow-line absolute left-0 right-0 top-[67px] h-px bg-[#906cc3]/60" />
        {CPX.map((x, i) => (
          <div key={x} className="absolute top-[28px] -translate-x-1/2 text-center" style={{ left: `${(((x + 3) / 112) * 100).toFixed(2)}%` }}>
            <div className={cx('mono mx-auto flex h-5 w-5 items-center justify-center rounded-full border text-[9px] font-bold transition-all', act === i ? 'border-[#DED1F2] bg-[#7043b0] text-white' : i < act ? 'border-[#906cc3] bg-[#31105e] text-[#DED1F2]' : 'border-[#4a3578] bg-[#150d28] text-[#8f7bb3]')}>{i < act ? '✓' : i + 1}</div>
            <div className="mx-auto h-[26px] w-px bg-[#5a3f8c]" />
            <div className={cx('mono mt-[22px] text-[8.5px] leading-tight', act === i ? 'text-white' : 'text-[#a692c8]')}>{['Evidence', 'Assess', 'Risk', 'Priority', 'Verify'][i]}</div>
          </div>
        ))}
        <div ref={mod} className="absolute top-[34px] -translate-x-1/2" style={{ opacity: 0 }}>
          <div className="relative h-7 w-9">
            <div ref={bad} className="absolute inset-0 rounded-md border border-[#ff6b81] bg-[#3a2230]"><div className="mx-1.5 mt-1.5 h-[3px] w-4 rounded bg-[#ff6b81]" /><div className="mx-1.5 mt-1 h-[3px] w-6 rounded bg-[#bda9d9]" /><div className="mx-1.5 mt-1 h-[3px] w-3 rounded bg-[#ff9f5a]" /></div>
            <div ref={good} className="absolute inset-0 rounded-md border border-[#DED1F2] bg-[#4d3585]"><div className="mx-1.5 mt-1.5 h-[3px] w-5 rounded bg-[#DED1F2]" /><div className="mx-1.5 mt-1 h-[3px] w-4 rounded bg-[#906cc3]" /><div className="mx-1.5 mt-1 h-[3px] w-5 rounded bg-[#DED1F2]" /></div>
          </div>
        </div>
      </div>
      <div className="mt-1 flex min-h-[26px] flex-wrap items-center gap-1.5">
        {chips.map((c) => (
          <span key={c.label} className="mono fade-up rounded-full border px-2 py-0.5 text-[9px] font-bold text-[#f3effa]" style={{ borderColor: SRC[c.src].c }}>
            <span style={{ color: SRC[c.src].c }}>{SRC[c.src].s}</span> {c.label}
          </span>
        ))}
        {stat && <span key={beat} className={cx('mono fade-up rounded-full border px-2.5 py-0.5 text-[9.5px] font-bold', stat.ok ? 'border-[#4fd8a4] text-[#4fd8a4]' : 'border-[#bfa8df] text-[#f3effa]')}>{stat.t}</span>}
      </div>
      <div className="mt-3 grid grid-cols-3 gap-2">
        <Tile label="RISK">{beat >= 9 ? <><Crit>HIGH</Crit> → <Ok>LOW</Ok></> : <Crit>▲ HIGH</Crit>}</Tile>
        <Tile label="ISSUES">{beat < 2 ? <Dim /> : beat >= 9 ? <><Crit>12</Crit> → <Ok>4</Ok></> : <Crit>{[0, 0, 4, 8][beat] ?? 12}</Crit>}</Tile>
        <Tile label="HEALTH">{beat >= 9 ? <Ok>↗ BETTER</Ok> : <Crit>↘ POOR</Crit>}</Tile>
      </div>
    </div>
  )
}

/* ───────── public component ───────── */
export function HeroBridge({ className, stage, preview = false }: { className?: string; stage?: number; preview?: boolean }) {
  const isMd = useMedia('(min-width: 768px)')
  const isLg = useMedia('(min-width: 1024px)')
  const clock = useClock(stage)
  const act = ACTIVE[clock.beat]
  const [live, setLive] = useState(LIVE[0])
  useEffect(() => {
    if ([0, 1, 6, 8, 10, 11].includes(clock.beat)) setLive(LIVE[clock.beat])
  }, [clock.beat])
  return (
    <div ref={clock.rootRef} className={cx(clock.playing ? '' : 'hb-paused', className)} data-checkpoint={act}>
      {isMd ? <Scene clock={clock} detail={isLg} /> : <Lite clock={clock} />}
      <Tracker clock={clock} />
      <p className="mono mt-2 text-[10.5px] leading-relaxed text-fg3">Visual metaphor · evidence → assessment → priority → human remediation → re-analysis → verification · no autonomous code changes</p>
      <p className="sr-only" aria-live="polite">{live}</p>
    </div>
  )
}

export default HeroBridge

export function RefineryFrame({ stage }: { stage: number }) {
  const rootRef = useRef<HTMLDivElement>(null)
  const time = SEEK[Math.min(4, stage)]
  const clock: Clock = { beat: beatAt(time), playing: false, toggle: () => {}, seek: () => {}, rootRef, sub: useCallback((listener) => { listener(time); return () => {} }, [time]) }
  return <div className="hb-paused refinery-frame"><Scene clock={clock} detail={false} /></div>
}
