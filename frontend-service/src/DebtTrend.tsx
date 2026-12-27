import { useEffect, useState } from "react"
import { TrendingUp } from "lucide-react"
import { getAnalysisDebtTrend, type AnalysisDebtTrend } from "./api/analysis"
import { useSelectedAnalysisId } from "./selectedAnalysis"
import { Button, Card, CardTitle, Empty, ErrorState, Info2, PageHeader, Stat } from "./ui"

function valueText(value: number | null | undefined, unit: string | null) {
  return typeof value === "number" && Number.isFinite(value)
    ? `${value.toLocaleString(undefined, { maximumFractionDigits: 2 })}${unit ? ` ${unit}` : ""}`
    : "Unavailable"
}

function dateText(value: string | null) {
  if (!value) return "Unavailable"
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? "Unavailable" : date.toLocaleString()
}

export default function DebtTrend() {
  const id = useSelectedAnalysisId()
  return <>
    <PageHeader eyebrow="Analysis results" title="Technical debt trend"
      desc="Current measurements, historical observations and forecasts are shown separately."
      actions={<Button variant="secondary" to="/app/overview">Back to results</Button>} />
    {id === null ? <Empty icon={<TrendingUp size={24} />} title="No analysis selected"
      desc="Choose a completed analysis from History to view its debt trend."
      cta={<Button to="/app/history">Open analysis history</Button>} /> :
      <TrendForAnalysis key={id} id={id} />}
  </>
}

function TrendForAnalysis({ id }: { id: number }) {
  const [data, setData] = useState<AnalysisDebtTrend | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError("")
    setData(null)
    getAnalysisDebtTrend(id, controller.signal).then((result) => {
      if (!controller.signal.aborted) setData(result)
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Debt trend could not be loaded.")
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [id, revision])

  if (loading) return <p role="status" className="text-sm text-fg2">Loading debt trend…</p>
  if (error) return <ErrorState title="Debt trend unavailable" desc={error}
    actions={<Button size="sm" onClick={() => setRevision((value) => value + 1)}>Retry</Button>} />
  if (!data) return <Empty icon={<TrendingUp size={24} />} title="No trend returned" desc="No debt trend is available for this analysis." />

  const history = data.historical?.points ?? []
  const forecasts = data.forecasts?.points ?? []
  const unit = data.unit
  return <div className="space-y-4">
    <Card>
      <CardTitle title="Current snapshot" q={`Analysis #${id} · Measured debt`} />
      <div className="grid gap-4 md:grid-cols-3">
        <Stat label="Technical debt" value={valueText(data.currentSnapshot?.value, unit)} />
        <Stat label="Measured at" value={dateText(data.currentSnapshot?.measuredAt ?? null)} />
        <Stat label="Revision" value={data.currentSnapshot?.revision?.slice(0, 12) ?? "Unavailable"} />
      </div>
    </Card>
    <Card>
      <CardTitle title="Historical observations" q={`Status · ${data.historical?.status ?? "Unavailable"}`} />
      {data.historical?.status === "INSUFFICIENT_DATA" && <div className="mb-3"><Info2>At least two distinct measured revisions are needed to show a historical trend.</Info2></div>}
      {!history.length ? <p className="text-sm text-fg2">No historical measurements returned.</p> : <>
        <HistoryPlot points={history} unit={unit} />
        <div className="overflow-x-auto">
          <table className="tbl min-w-[480px]">
            <thead><tr><th>Analysis</th><th>Revision</th><th>Measured at</th><th>Debt</th></tr></thead>
            <tbody>{history.map((point) => <tr key={point.analysisId}>
              <td>#{point.analysisId}</td><td className="mono">{point.revision?.slice(0, 12) ?? "Unavailable"}</td>
              <td>{dateText(point.measuredAt)}</td><td>{valueText(point.value, unit)}</td>
            </tr>)}</tbody>
          </table>
        </div>
      </>}
    </Card>
    <Card>
      <CardTitle title="Forecast" q={`Status · ${data.forecasts?.status ?? "Unavailable"}`} />
      <div className="mb-4"><Info2>Forecasts are estimates. A persistence forecast carries the latest measured value forward.</Info2></div>
      {!forecasts.length ? <p className="text-sm text-fg2">No forecast records returned.</p> :
        <div className="grid gap-3 lg:grid-cols-2">{forecasts.map((point, index) => {
          const persistence = point.modelVersion?.toLowerCase().includes("persistence")
          const available = point.status === "AVAILABLE"
          return <Card key={`${point.horizonUnit}-${point.horizon}-${index}`} level={2}>
            <CardTitle title={`Horizon · ${point.horizon} ${point.horizonUnit ?? "unit unavailable"}`}
              q={`Status · ${point.status ?? "Unavailable"}`} />
            <div className="grid grid-cols-2 gap-3">
              <Stat label="Predicted debt" value={valueText(available ? point.predictedValue : null, unit)} />
              <Stat label="Predicted change" value={valueText(available ? point.predictedChange : null, unit)} />
            </div>
            <p className="mt-3 text-xs text-fg3">Interval · {valueText(point.intervalLower, unit)} to {valueText(point.intervalUpper, unit)}</p>
            <p className="mt-1 text-xs text-fg3">Endpoint · {point.endpointUtc ? dateText(point.endpointUtc) :
              point.endpointRevisionIndex !== null ? `Revision index ${point.endpointRevisionIndex}` : "Unavailable"}</p>
            <p className="mt-1 text-xs text-fg3">Model · {point.modelVersion ?? "Unavailable"}{persistence ? " · Persistence baseline" : ""}</p>
            {point.unavailableReason && <p className="mt-2 text-sm text-fg2">{point.unavailableReason}</p>}
          </Card>
        })}</div>}
    </Card>
  </div>
}

function HistoryPlot({ points, unit }: { points: NonNullable<NonNullable<AnalysisDebtTrend["historical"]>["points"]>; unit: string | null }) {
  const values = points.map((point) => point.value).filter((value): value is number => typeof value === "number" && Number.isFinite(value))
  if (!values.length) return null
  const min = values.reduce((a, b) => Math.min(a, b))
  const max = values.reduce((a, b) => Math.max(a, b))
  const coords = points.map((point, index) => typeof point.value === "number" && Number.isFinite(point.value) ? {
    x: points.length === 1 ? 300 : 24 + index * 552 / (points.length - 1),
    y: max === min ? 90 : 150 - (point.value - min) * 120 / (max - min),
  } : null)
  return <div className="mb-3">
    <svg viewBox="0 0 600 180" className="w-full" role="img" aria-label="Historical debt by revision order">
      <path d="M24 15 V150 H576" stroke="currentColor" opacity=".25" fill="none" />
      {coords.map((point, index) => {
        const previous = index > 0 ? coords[index - 1] : null
        return point && <g key={points[index].analysisId}>
          {previous && <line x1={previous.x} y1={previous.y} x2={point.x} y2={point.y} stroke="#906cc3" strokeWidth="2" />}
          <circle cx={point.x} cy={point.y} r="4" fill="#bfa8df">
            <title>{`Analysis #${points[index].analysisId}: ${valueText(points[index].value, unit)}`}</title>
          </circle>
        </g>
      })}
      <text x="300" y="173" textAnchor="middle" fill="currentColor" fontSize="11">Revision order</text>
    </svg>
    <p className="text-xs text-fg3">Measured range · {valueText(min, unit)} – {valueText(max, unit)}</p>
  </div>
}
