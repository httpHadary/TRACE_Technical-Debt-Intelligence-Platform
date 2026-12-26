import { useEffect, useState } from "react"
import { useParams, useSearchParams } from "react-router"
import { FileText } from "lucide-react"
import { getAnalysisFile, type AnalysisFileDetail } from "./api/analysis"
import { useSelectedAnalysisId } from "./selectedAnalysis"
import { Button, Card, CardTitle, Empty, ErrorState, Info2, PageHeader, Stat } from "./ui"

function metric(value: number | null | undefined, unit = "") {
  return typeof value === "number" && Number.isFinite(value) ? `${value.toLocaleString()}${unit}` : "Unavailable"
}

function Metrics({ items }: { items: [string, string][] }) {
  return <div className="grid grid-cols-2 gap-4 md:grid-cols-3">
    {items.map(([label, value]) => <Stat key={label} label={label} value={value} />)}
  </div>
}

export default function FileDetails() {
  const id = useSelectedAnalysisId()
  const { fileId: rawFileId } = useParams()
  const [params] = useSearchParams()
  const view = params.get("view")
  const backToFiles = view && ["hotspots", "backlog", "evidence"].includes(view) ? `/app/files?view=${view}` : "/app/files"
  const fileId = Number(rawFileId)
  if (id === null) return <Empty icon={<FileText size={24} />} title="No analysis selected"
    desc="Select an analysis from History to view file details."
    cta={<Button to="/app/history">Open analysis history</Button>} />
  if (!rawFileId || !/^\d+$/.test(rawFileId) || !Number.isSafeInteger(fileId) || fileId <= 0)
    return <Empty icon={<FileText size={24} />} title="Invalid file ID" desc="Return to the files table to select a file."
      cta={<Button to={backToFiles}>Back to files</Button>} />
  return <FileForAnalysis key={`${id}-${fileId}`} id={id} fileId={fileId} backToFiles={backToFiles} />
}

function FileForAnalysis({ id, fileId, backToFiles }: { id: number; fileId: number; backToFiles: string }) {
  const [data, setData] = useState<AnalysisFileDetail | null>(null)
  const [error, setError] = useState("")
  const [loading, setLoading] = useState(true)
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError("")
    setData(null)
    getAnalysisFile(id, fileId, controller.signal).then((result) => {
      if (!controller.signal.aborted) setData(result)
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "File details could not be loaded.")
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [id, fileId, revision])

  return <>
    <PageHeader eyebrow={`Analysis #${id} · File details`} title={data?.file.path ?? "File details"}
      desc={data?.file.language ?? undefined} actions={<Button variant="secondary" to={backToFiles}>Back to files</Button>} />
    {loading ? <p role="status" className="text-sm text-fg2">Loading file details…</p> :
      error ? <ErrorState title="File details unavailable" desc={error}
        actions={<Button size="sm" onClick={() => setRevision((value) => value + 1)}>Retry</Button>} /> :
      data && <div className="space-y-4">
        <Card>
          <CardTitle title="Review priority" q="Priority is based on the backend assessment." />
          <Metrics items={[
            ["Priority", data.file.risk?.priority ?? "Unavailable"],
            ["Risk score", metric(data.file.risk?.riskScore)],
            ["Adjusted effort", metric(data.file.remediation?.adjustedMinutes, " min")],
            ["Base effort", metric(data.file.remediation?.baseMinutes, " min")],
          ]} />
          <p className="mt-4 text-sm text-fg2">{data.file.risk?.reason ?? "Priority explanation unavailable."}</p>
          <Info2>{data.file.risk?.priorityStatus === "HEURISTIC" ? "Heuristic priority." : `Priority status: ${data.file.risk?.priorityStatus ?? "Unavailable"}.`}</Info2>
        </Card>
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardTitle title="Git activity" q={`Window: ${metric(data.gitDetails?.windowDays, " days")}`} />
            <Metrics items={[
              ["Commits", metric(data.gitDetails?.commitCount)],
              ["Contributors", metric(data.gitDetails?.contributorsCount)],
              ["Lines added", metric(data.gitDetails?.linesAdded)],
              ["Lines deleted", metric(data.gitDetails?.linesDeleted)],
              ["Code churn", metric(data.gitDetails?.codeChurn)],
              ["Commits · 90d", metric(data.gitDetails?.commits90d)],
            ]} />
          </Card>
          <Card>
            <CardTitle title="Sonar metrics" />
            <Metrics items={[
              ["Bugs", metric(data.sonarDetails?.bugs)],
              ["Code smells", metric(data.sonarDetails?.codeSmells)],
              ["Complexity", metric(data.sonarDetails?.complexity)],
              ["Cognitive complexity", metric(data.sonarDetails?.cognitiveComplexity)],
              ["Non-comment LOC", metric(data.sonarDetails?.ncloc)],
              ["Duplicated lines density", metric(data.sonarDetails?.duplicatedLinesDensity, "%")],
            ]} />
          </Card>
          <Card>
            <CardTitle title="Architecture" />
            <Metrics items={[
              ["Incoming dependencies", metric(data.architectureDetails?.incomingDependencies)],
              ["Outgoing dependencies", metric(data.architectureDetails?.outgoingDependencies)],
              ["SCC ID", metric(data.architectureDetails?.sccId)],
              ["SCC size", metric(data.architectureDetails?.sccSize)],
            ]} />
            <div className="mt-4"><Info2>SCC means strongly connected component.</Info2></div>
          </Card>
          <Card>
            <CardTitle title="SATD comments" q="Self-admitted technical debt identified in this file." />
            {data.satdComments === null ? <p className="text-sm text-fg2">Comments unavailable.</p> :
              data.satdComments.length === 0 ? <p className="text-sm text-fg2">No SATD comments returned.</p> :
                <div className="space-y-3">{data.satdComments.map((comment) => <div key={comment.commentId} className="rounded-lg border border-line p-3">
                  <div className="text-xs text-fg3">{comment.satdType ?? "Type unavailable"} · Lines {metric(comment.lineStart)} – {metric(comment.lineEnd)}</div>
                  <p className="mt-2 whitespace-pre-wrap break-words text-sm">{comment.commentText ?? "Comment text unavailable"}</p>
                  <div className="mt-2 text-xs text-fg3">Confidence {metric(comment.confidence)} · Model {comment.modelVersion ?? "Unavailable"}</div>
                </div>)}</div>}
          </Card>
        </div>
      </div>}
  </>
}
