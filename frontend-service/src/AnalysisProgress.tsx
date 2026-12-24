import { useEffect, useState } from "react"
import { Check, Circle, GitBranch, Loader2, X } from "lucide-react"
import { ApiError } from "./api/client"
import { getAnalysis, type AnalysisView } from "./api/analysis"
import { useSelectedAnalysisId } from "./selectedAnalysis"
import { Card, CardTitle, Button, Meter, ErrorState, Info2, Empty } from "./ui"

const pollInterval = 5000

function stageLabel(stage: string) {
  return stage.toLowerCase().split("_").map((word) => word.charAt(0).toUpperCase() + word.slice(1)).join(" ")
}

export default function AnalysisProgress() {
  const id = useSelectedAnalysisId()
  const [analysis, setAnalysis] = useState<AnalysisView | null>(null)
  const [error, setError] = useState("")
  const [retrying, setRetrying] = useState(false)
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    setAnalysis(null)
    setError("")
    setRetrying(false)
    if (id === null) return
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined
    const schedule = () => { timer = setTimeout(() => void poll(), pollInterval) }
    async function poll() {
      try {
        const result = await getAnalysis(id!, controller.signal)
        if (controller.signal.aborted) return
        setAnalysis(result)
        setError("")
        setRetrying(false)
        if (result.status !== "COMPLETED" && result.status !== "FAILED") schedule()
      } catch (failure) {
        if (controller.signal.aborted) return
        const transient = failure instanceof ApiError && [0, 502, 503, 504].includes(failure.status)
        setError(failure instanceof Error ? failure.message : "Analysis progress could not be loaded.")
        setRetrying(transient)
        if (transient) schedule()
      }
    }
    void poll()
    return () => {
      controller.abort()
      if (timer !== undefined) clearTimeout(timer)
    }
  }, [id, revision])

  if (id === null) return <Empty icon={<Circle size={24} />} title="No analysis selected"
    desc="Choose an analysis in History or create one from Repositories."
    cta={<Button to="/app/history">Open analysis history</Button>} />

  const stages = analysis?.stages ?? []
  const finished = stages.filter((stage) => ["COMPLETED", "SKIPPED"].includes(stage.status)).length
  const percent = stages.length ? Math.round(finished / stages.length * 100) : null
  const terminal = analysis?.status === "COMPLETED" || analysis?.status === "FAILED"
  return <div className="space-y-4">
    {error && <ErrorState title="Progress could not be refreshed" desc={error + (retrying ? " Retrying automatically." : "")}
      actions={<Button size="sm" onClick={() => setRevision((value) => value + 1)}>Retry</Button>} />}
    {!analysis && !error && <p role="status" className="text-sm text-fg2">Loading analysis #{id}…</p>}
    {analysis && <Card level={3}>
      <CardTitle title={analysis.status === "COMPLETED" ? "Analysis completed" : analysis.status === "FAILED" ? "Analysis failed" : "Analysis progress"}
        q={`Analysis #${analysis.id} · ${analysis.repository}`}
        right={<span className="mono flex items-center gap-2 text-xs text-fg2"><GitBranch size={14} />{analysis.branch}</span>} />
      <div className="mb-4" role="status" aria-live="polite">
        <div className="text-xl font-bold">{analysis.status}</div>
        <div className="mt-1 text-sm text-fg3">Commit · {analysis.commitSha?.slice(0, 12) ?? "Unavailable"}</div>
        {analysis.currentStage && <div className="mt-1 text-sm text-fg2">Current stage · {stageLabel(analysis.currentStage)}</div>}
      </div>
      {percent !== null && <div className="mb-4" role="progressbar" aria-label="Finished stages"
        aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}>
        <div className="mb-2 text-xs text-fg3">{finished} of {stages.length} stages completed or skipped</div>
        <Meter v={percent} />
      </div>}
      {stages.length ? <div className="grid gap-2 md:grid-cols-2">
        {stages.map((stage) => <div key={`${stage.stage}-${stage.attempt}`} className={`flex items-start gap-3 rounded-xl border p-3 ${stage.status === "RUNNING" ? "selection-active" : "border-line"}`}>
          {stage.status === "COMPLETED" ? <Check size={18} className="text-ok" /> :
            stage.status === "RUNNING" ? <Loader2 size={18} className="animate-spin text-accent" /> :
            stage.status === "FAILED" ? <X size={18} className="text-med" /> : <Circle size={18} className="text-fg3" />}
          <div><div className="text-sm font-semibold">{stageLabel(stage.stage)}</div>
            <div className="text-xs text-fg3">{stage.status} · Attempt {stage.attempt}</div>
            {stage.errorMessage && <p className="mt-1 text-xs text-med">{stage.errorMessage}</p>}
          </div>
        </div>)}
      </div> : <Info2>Stage details are not available yet.</Info2>}
      {analysis.status === "FAILED" && <ErrorState title="Analysis failed"
        desc={analysis.errorMessage ?? "The backend did not provide a failure reason."}
        actions={<Button size="sm" to="/app/repositories">Create a new analysis</Button>} />}
      {analysis.status === "COMPLETED" && <Info2>The final assessment screen will be connected in Task 4.</Info2>}
      {!terminal && !error && <Info2>Progress refreshes automatically every 5 seconds.</Info2>}
    </Card>}
    <Button variant="secondary" to={analysis ? `/app/history?repo=${encodeURIComponent(analysis.repository)}` : "/app/history"}>Analysis history</Button>
  </div>
}
