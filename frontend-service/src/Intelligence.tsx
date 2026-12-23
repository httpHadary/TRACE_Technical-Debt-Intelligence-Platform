import { useRepositoryData } from "./RepositoryData"
import { useState } from "react"
import {
  Sparkles,
  ArrowRight,
  Check,
  RotateCcw,
  GitCompare,
  TrendingUp,
  ShieldCheck,
} from "lucide-react"
import {
  Button,
  Card,
  CardTitle,
  PageHeader,
  KindTag,
  PrototypeNotice,
  RiskBadge,
  Level,
  Priority,
  SrcList,
  Select,
  Dialog,
  Meter,
  Info2,
  useToast,
  type Kind,
  ErrorState,
  Code,
  SearchBox,
} from "./ui"

export function OutlookPanel({ compact = false }: { compact?: boolean }) {
  const { trend, debts, text } = useRepositoryData()

  const [horizon, setHorizon] = useState("30 days")
  const days = Number.parseInt(horizon)
  const latest = trend[trend.length - 1]
  const first = trend[0]
  const elapsed = Math.max(1, (Date.parse(`${latest.d}, 2026`) - Date.parse(`${first.d}, 2026`)) / 86400000)
  const projected = Math.max(
    0,
    Math.round(latest.debt + ((latest.debt - first.debt) / elapsed) * days),
  )
  const uncertainty = Math.round(days * 0.22 + 2)
  const forecastHigh = Math.max(
    0,
    Math.round(latest.high + ((latest.high - first.high) / elapsed) * days),
  )
  return (
    <Card level={2} className={compact ? "mb-4" : ""}>
      <CardTitle
        title="Future outlook"
        q="Estimated trajectory if observed development and remediation patterns continue"
        right={
          !compact && (
            <Select
              label="Forecast horizon"
              value={horizon}
              onChange={setHorizon}
              options={["30 days", "60 days", "90 days"]}
            />
          )
        }
      />
      <KindTag k="projected" />
      <div className="mt-4 grid gap-4 md:grid-cols-[1.2fr_1fr]">
        <div>
          <svg
            viewBox="0 0 540 190"
            className="w-full"
            role="img"
            aria-label={`Estimated debt forecast: current ${latest.debt}, projected ${projected} in ${days} days, range ${Math.max(0, projected - uncertainty)} to ${projected + uncertainty}`}
          >
            {[40, 90, 140].map((height) => (
              <line
                key={height}
                x1="32"
                x2="510"
                y1={height}
                y2={height}
                stroke="var(--line)"
              />
            ))}
            <line
              x1="337"
              x2="337"
              y1="22"
              y2="152"
              stroke="var(--line-strong)"
              strokeDasharray="4 4"
            />
            <polygon
              points={`337,${145 - latest.debt * 1.7} 500,${145 - Math.min(65, projected + uncertainty) * 1.7} 500,${145 - Math.max(0, projected - uncertainty) * 1.7}`}
              fill="var(--med)"
              opacity=".1"
            />
            <polyline
              points={trend
                .map(
                  (point, index) =>
                    `${32 + index * 61},${145 - point.debt * 1.7}`,
                )
                .join(" ")}
              stroke="var(--accent)"
              strokeWidth="3"
              fill="none"
            />
            <path
              d={`M337,${145 - latest.debt * 1.7} L500,${145 - projected * 1.7}`}
              stroke="var(--med)"
              strokeWidth="3"
              strokeDasharray="6 5"
              fill="none"
            />
            <circle
              cx="337"
              cy={145 - latest.debt * 1.7}
              r="4"
              fill="var(--accent)"
            />
            <circle
              cx="500"
              cy={145 - projected * 1.7}
              r="4"
              fill="var(--med)"
            />
            <text x="32" y="173" fill="var(--fg-2)" fontSize="12">
              {first.d}
            </text>
            <text
              x="337"
              y="173"
              textAnchor="middle"
              fill="var(--fg-2)"
              fontSize="12"
            >
              {latest.d} · current
            </text>
            <text
              x="510"
              y="173"
              textAnchor="end"
              fill="var(--med)"
              fontSize="12"
            >
              +{days} days
            </text>
          </svg>
          <div className="map-legend">
            <span>━ Historical observations</span>
            <span className="text-med">┄ Projected estimate</span>
            <span>Shaded area = estimated uncertainty range</span>
          </div>
        </div>
        <div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <div className="eyebrow">Current debt</div>
              <div className="mono mt-2 text-3xl">{latest.debt}</div>
              <div className="text-xs text-fg3">{text("AN-042 · measured evidence")}</div>
            </div>
            <div>
              <div className="eyebrow text-med">Projected debt</div>
              <div className="mono mt-2 text-3xl text-med">~{projected}</div>
              <div className="text-xs text-fg3">
                Estimated range {Math.max(0, projected - uncertainty)}–
                {projected + uncertainty}
              </div>
            </div>
          </div>
          <p className="mt-4 text-xs leading-relaxed text-fg2">
            Repository debt changed from {first.debt} to {latest.debt} over {elapsed} days — projected high-risk candidates: ~{forecastHigh}
          </p>
          <p className="mt-3 text-xs leading-relaxed text-fg2">{debts[0].file} has {debts[0].churn} changes, complexity {debts[0].cx} and {debts[0].bugfix} bug-fix commits. Concentrated maintenance pressure can persist while aggregate debt improves.</p>
        </div>
      </div>
      <Info2>
        Trend-based linear extrapolation of six historical observations, not a
        validated predictive model or a confidence interval — changes in scope,
        staffing or remediation may invalidate this outlook
      </Info2>
      {compact && (
        <Button
          size="sm"
          variant="tertiary"
          className="mt-3 !px-0"
          to="/app/outlook"
        >
          Explore forecast evidence
          <ArrowRight size={14} />
        </Button>
      )}
    </Card>
  )
}

export default function FutureOutlook() {
  const { trend, debts, text } = useRepositoryData()

  return (
    <>
      <PageHeader
        eyebrow="Engineering intelligence / future outlook"
        title="Current evidence, projected outcomes"
        desc="Use historical observations to explore a possible trajectory — estimates are not guaranteed future results"
      />
      <OutlookPanel />
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <Card>
          <CardTitle title="What the projection uses" />
          <SrcList list={["Sonar", "Git", "Arch"]} />
          <ul className="mt-4 space-y-2 text-sm text-fg2">
            <li>Debt candidates: {trend[0].debt} → {trend[trend.length - 1].debt} across the observed period</li>
            <li>High-risk items: 15 → 6</li>
            <li>Architecture cycles: 5 → 1</li>
            <li>Complexity and code smells decreased in the recorded period</li>
          </ul>
          <Button
            size="sm"
            variant="secondary"
            className="mt-4"
            to="/app/evolution"
          >
            Inspect historical trend
          </Button>
        </Card>
        <Card>
          <CardTitle
            title="Recommended next action"
            q="Evidence-based prioritization, not an AI verdict"
          />
          <Priority p="P1" />
          <p className="my-3 text-sm text-fg2">{text(" Investigate PaymentService first — increasing local churn and coupling remain despite the improving repository trend ")}</p>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" to={text("/app/remediation?items=TD-101")}>
              Plan remediation
            </Button>
            <Button size="sm" variant="secondary" to={text("/app/debt/TD-101")}>
              Inspect evidence
            </Button>
          </div>
        </Card>
      </div>
    </>
  )
}

export { default as RemediationWorkspace } from "./RemediationWorkspace"
