import { Check, Circle, GitBranch, Loader2, RotateCcw } from "lucide-react"
import { Card, CardTitle, Button, Meter, Stat, ErrorState, Info2 } from "./ui"
import { usePrototype } from "./Prototype"
import { useRepositoryData } from "./RepositoryData"
import { stagesFor } from "./analysisPipeline"
import { isAnalysisIntegrationAvailable } from "./integration"

export default function AnalysisProgress() {
  const { store, startAnalysis } = usePrototype()
  const { repository, snapshots } = useRepositoryData()
  const run = store.runs.find((item) => item.id === store.latestRun)
  const latest = snapshots[snapshots.length - 1]
  const stages = stagesFor(run?.satd ?? store.analysis.satd)
  const active = !!run && ["Queued", "Running"].includes(run.status)
  const complete = run?.status === "Completed"
  const percent = complete ? 100 : run ? Math.round(run.completed / Math.max(1, run.total) * 100) : 0
  const count = complete ? stages.length : Math.floor(percent / 100 * stages.length)
  const summary = run?.summary ?? latest
  if (!isAnalysisIntegrationAvailable)
    return <Info2>Analysis APIs are not integrated yet. No analysis has been submitted and no sample result is shown as live data.</Info2>
  return (
    <div className="space-y-4">
      <Card level={3}>
        <CardTitle title={complete ? "Analysis completed" : active ? "Analysis in progress" : run?.status === "Failed" ? "Analysis failed" : "Ready to analyze"} q={`${repository.owner}/${repository.name}`} right={<span className="mono flex items-center gap-2 text-xs text-fg2"><GitBranch size={14} />{run?.branch ?? store.analysis.branch}</span>} />
        <div className="mb-4 flex flex-wrap items-end justify-between gap-4" role="status" aria-live="polite">
          <div>
            <div className="text-xl font-bold">{complete ? "Backlog and insights are ready" : run?.stage ?? "Review configuration, then run analysis"}</div>
            <div className="mt-1 text-sm text-fg3">{run?.scope ?? store.analysis.scope} · {complete ? "Completed" : active ? run?.status : "Awaiting analysis"}</div>
          </div>
          <div className="mono text-4xl font-bold">{percent}%</div>
        </div>
        <div role="progressbar" aria-label="Repository analysis progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent} aria-valuetext={`${percent}% · ${run?.stage ?? "Ready"}`}>
          <Meter v={percent} />
        </div>
        <div className="mt-5 grid gap-2 md:grid-cols-2">
          {stages.map((stage, index) => {
            const done = index < count
            const current = active && index === count
            return <div key={stage.name} className={`flex items-start gap-3 rounded-xl border p-3 ${current ? "selection-active" : "border-line"}`}>
              {done ? <Check size={18} className="mt-1 shrink-0 text-ok" /> : current ? <Loader2 size={18} className="mt-1 shrink-0 animate-spin text-accent" /> : <Circle size={18} className="mt-1 shrink-0 text-fg3" />}
              <div><div className="text-sm font-semibold">{stage.name} <span className="ml-2 text-xs text-fg3">{done ? "Completed" : current ? "Active" : "Remaining"}</span></div><div className="mt-1 text-xs text-fg3">{stage.detail}</div></div>
            </div>
          })}
        </div>
        {!active && <div className="mt-5 flex flex-wrap gap-2">
          {complete && <Button to="/app/overview">Continue to analysis results</Button>}
          <Button variant="secondary" onClick={() => void startAnalysis()}><RotateCcw size={15} />{complete ? "Run new analysis" : "Run analysis"}</Button>
          <Button variant="tertiary" to="/app/configure">Configure analysis</Button>
        </div>}
      </Card>
      {run?.status === "Failed" && <ErrorState title="Analysis could not be completed" desc={run.error ?? "Review configuration and retry the analysis."} actions={<Button size="sm" onClick={() => void startAnalysis()}>Retry analysis</Button>} />}
      {complete && <Card>
        <CardTitle title="Final assessment" q={`Source snapshot ${run.snapshot ?? latest.id} · ${run.commit ?? latest.commit}`} />
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <Stat label="Debt candidates" value={summary.debt} /><Stat label="High risk" value={summary.high} /><Stat label="Architecture cycles" value={summary.cycles} /><Stat label="Estimated effort" value={`${summary.effort}h`} />
        </div>
        <div className="mt-4 flex flex-wrap gap-2"><Button size="sm" variant="secondary" to="/app/backlog">Open prioritized backlog</Button><Button size="sm" variant="secondary" to="/app/compare">Compare before / after</Button></div>
      </Card>}
    </div>
  )
}
