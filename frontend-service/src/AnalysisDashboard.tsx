import { useEffect, useState } from "react"
import { BarChart3 } from "lucide-react"
import { ApiError } from "./api/client"
import { getAnalysisResult, type AnalysisResult } from "./api/analysis"
import { useSelectedAnalysisId } from "./selectedAnalysis"
import { Button, Card, CardTitle, Empty, ErrorState, Info2, PageHeader, Stat } from "./ui"

function number(value: number | null | undefined, unit = "") {
  return typeof value === "number" && Number.isFinite(value)
    ? `${value.toLocaleString(undefined, { maximumFractionDigits: 2 })}${unit}`
    : "Unavailable"
}

function label(value: string) {
  return value.toLowerCase().replace(/_/g, " ").replace(/^./, (letter) => letter.toUpperCase())
}

export default function AnalysisDashboard() {
  const id = useSelectedAnalysisId()
  return <>
    <PageHeader eyebrow="Repository analysis" title="Repository overview" desc="Assessment and evidence coverage for the selected analysis."
      actions={<Button variant="secondary" to="/app/history">Analysis history</Button>} />
    {id === null ? <Empty icon={<BarChart3 size={24} />} title="No analysis selected"
      desc="Select a completed analysis in History to view its assessment."
      cta={<Button to="/app/history">Open analysis history</Button>} /> : <Assessment key={id} id={id} />}
  </>
}

function Assessment({ id }: { id: number }) {
  const [result, setResult] = useState<AnalysisResult | null>(null)
  const [error, setError] = useState("")
  const [notReady, setNotReady] = useState(false)
  const [revision, setRevision] = useState(0)
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError("")
    setNotReady(false)
    setResult(null)
    getAnalysisResult(id, controller.signal).then((response) => {
      if (!controller.signal.aborted) setResult(response)
    }).catch((failure: unknown) => {
      if (controller.signal.aborted) return
      if (failure instanceof ApiError && failure.status === 409) setNotReady(true)
      else setError(failure instanceof Error ? failure.message : "The assessment could not be loaded.")
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [id, revision])

  const retry = <Button size="sm" onClick={() => setRevision((value) => value + 1)}>Refresh</Button>
  if (loading) return <p role="status" className="text-sm text-fg2">Loading assessment for analysis #{id}…</p>
  if (notReady) return <Empty icon={<BarChart3 size={24} />} title="Assessment not ready"
    desc="The backend has not published a final assessment for this analysis."
    cta={<><Button to="/app/monitor">View progress</Button>{retry}</>} />
  if (error) return <ErrorState title="Assessment unavailable" desc={error} actions={retry} />
  const assessment = result?.assessment
  if (!assessment) return <Empty icon={<BarChart3 size={24} />} title="No assessment available" desc="The backend returned no assessment." cta={retry} />
  if (result?.schemaVersion !== "trace.final-assessment.v1" || assessment.schemaVersion !== "trace.final-assessment.v1")
    return <ErrorState title="Unsupported assessment version" desc="This dashboard cannot interpret the returned assessment schema." actions={retry} />

  const debt = assessment.technicalDebt
  const risk = assessment.riskAndPriority
  const satd = assessment.satd
  const architecture = assessment.architecture
  const forecast = assessment.forecast
  const models = [...new Set((forecast?.forecasts ?? []).map((item) => item.modelVersion).filter((value): value is string => !!value))]
  return <div className="space-y-4">
    <Card level={3}>
      <CardTitle title={assessment.identity?.repository ?? "Repository assessment"}
        q={`Analysis #${id} · ${result?.assessmentStatus ?? "Status unavailable"}`}
        right={retry} />
      <p className="mono mb-4 text-xs text-fg3">{assessment.identity?.branch ?? "Unavailable"} · {assessment.identity?.commitSha?.slice(0, 12) ?? "Unavailable"}</p>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Technical debt" value={number(debt?.totalTdMinutes, " min")} />
        <Stat label="Adjusted remediation" value={number(debt?.adjustedRemediationMinutes, " min")} />
        <Stat label="Production files" value={number(assessment.scope?.eligibleProductionFiles)} />
        <Stat label="Discovered files" value={number(assessment.scope?.discoveredFiles)} />
      </div>
    </Card>
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardTitle title="Technical debt" q="Measured assessment values" />
        <div className="grid grid-cols-2 gap-4">
          <Stat label="Base remediation" value={number(debt?.baseRemediationMinutes, " min")} />
          <Stat label="Debt ratio" value={number(debt?.projectDebtRatio)} />
          <Stat label="Non-comment lines" value={number(debt?.projectNcloc)} />
          <Stat label="Files with adjusted effort" value={number(debt?.filesWithAdjustedRemediation)} />
        </div>
      </Card>
      <Card>
        <CardTitle title="Review priority" q={risk?.interpretation === "HEURISTIC_REVIEW_PRIORITY" ? "Heuristic review priority · not a model risk prediction" : risk?.interpretation ?? "Interpretation unavailable"} />
        {risk?.priorityCounts && Object.keys(risk.priorityCounts).length ? <div className="grid grid-cols-2 gap-4">
          {Object.entries(risk.priorityCounts).map(([key, value]) => <Stat key={key} label={label(key)} value={number(value)} />)}
        </div> : <Info2>Priority counts unavailable.</Info2>}
        <div className="mt-3 text-xs text-fg3">Model status · {risk?.modelStatusCounts ? Object.entries(risk.modelStatusCounts).map(([key, value]) => `${label(key)}: ${number(value)}`).join(" · ") || "Unavailable" : "Unavailable"}</div>
      </Card>
      <Card>
        <CardTitle title="Self-admitted technical debt" q={`Stage · ${satd?.stageStatus ?? "Unavailable"}`} />
        <div className="grid grid-cols-2 gap-4">
          <Stat label="Comments" value={number(satd?.totalComments)} />
          <Stat label="Average classifier confidence" value={number(satd?.averageConfidence)} />
          {Object.entries(satd?.typeCounts ?? {}).map(([key, value]) => <Stat key={key} label={label(key)} value={number(value)} />)}
        </div>
      </Card>
      <Card>
        <CardTitle title="Architecture" q={`Stage · ${architecture?.stageStatus ?? "Unavailable"}`} />
        <div className="grid grid-cols-2 gap-4">
          <Stat label="Dependency edges" value={number(architecture?.dependencyEdges)} />
          <Stat label="Files in cycles" value={number(architecture?.filesInCycles)} />
          <Stat label="Adjusted remediation" value={number(architecture?.adjustedRemediationMinutes, " min")} />
          <Stat label="Files with adjusted effort" value={number(architecture?.filesWithAdjustedRemediation)} />
        </div>
      </Card>
      <Card>
        <CardTitle title="Forecast availability" />
        <p className="text-sm">Status · {forecast?.status ?? "Unavailable"}</p>
        <p className="mt-1 text-sm">Forecast records · {number(forecast?.count)}</p>
        <p className="mt-1 text-xs text-fg3">Models · {models.join(", ") || "Unavailable"}</p>
        {models.some((model) => model.toLowerCase().includes("persistence")) && <Info2>Persistence is a baseline forecast that carries the latest value forward.</Info2>}
      </Card>
      <Card>
        <CardTitle title="Evidence coverage" />
        {Object.entries(assessment.coverage ?? {}).map(([key, values]) => <div key={key} className="border-b border-line py-2 text-sm last:border-0">
          <div className="font-semibold">{label(key)}</div>
          <div className="text-xs text-fg3">{values ? Object.entries(values).map(([name, value]) => `${label(name)}: ${number(value)}`).join(" · ") : "Unavailable"}</div>
        </div>)}
      </Card>
    </div>
    {!!assessment.limitations?.length && <Card>
      <CardTitle title="Assessment limitations" />
      <ul className="list-disc space-y-1 pl-5 text-sm text-fg2">{assessment.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
    </Card>}
    <div className="flex flex-wrap gap-2">
      <Button to="/app/files">View files</Button>
      <Button variant="secondary" to="/app/architecture">View dependency graph</Button>
      <Button variant="secondary" to="/app/satd">View SATD comments</Button>
      <Button variant="secondary" to="/app/evolution">View debt trend</Button>
      <Button variant="secondary" to="/app/monitor">View analysis progress</Button>
    </div>
  </div>
}
