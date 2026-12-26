import { useEffect, useState } from "react"
import { Link, useSearchParams } from "react-router"
import { FileText } from "lucide-react"
import { getAnalysisFiles, type AnalysisFilesPage, type FileSort } from "./api/analysis"
import { useSelectedAnalysisId } from "./selectedAnalysis"
import { Button, Empty, ErrorState, Info2, PageHeader, Tabs } from "./ui"

function metric(value: number | null | undefined, unit = "") {
  return typeof value === "number" && Number.isFinite(value) ? `${value.toLocaleString()}${unit}` : "Unavailable"
}

const views = {
  Hotspots: { key: "hotspots", sort: "priority", description: "Review files ranked by the backend's review priority. Priority may be heuristic." },
  "Debt Backlog": { key: "backlog", sort: "remediation", description: "Read-only file estimates, sorted by adjusted remediation effort." },
  Evidence: { key: "evidence", sort: "path", description: "Open a file to inspect its Git, Sonar, architecture and SATD evidence." },
} as const
type FileView = keyof typeof views

export default function FilesTable() {
  const id = useSelectedAnalysisId()
  const [params, setParams] = useSearchParams()
  const view = (Object.keys(views) as FileView[]).find((name) => views[name].key === params.get("view")) ?? "Evidence"
  const config = views[view]
  return <>
    <PageHeader eyebrow="Analysis results / Files" title={view} desc={config.description}
      actions={id !== null ? <Button variant="secondary" to="/app/overview">Back to results</Button> : undefined} />
    <div className="mb-4"><Tabs items={Object.keys(views) as FileView[]} value={view}
      onChange={(next) => setParams({ view: views[next].key })} /></div>
    {view === "Debt Backlog" && <div className="mb-4"><Info2>Assignment and completion tracking are unavailable for this file-based backlog.</Info2></div>}
    {id === null ? <Empty icon={<FileText size={24} />} title="No analysis selected" desc="Select an analysis from History."
      cta={<Button to="/app/history">Open analysis history</Button>} /> : <FilesForAnalysis key={`${id}-${view}`} id={id} initialSort={config.sort} viewKey={config.key} />}
  </>
}

function FilesForAnalysis({ id, initialSort, viewKey }: { id: number; initialSort: FileSort; viewKey: string }) {
  const [page, setPage] = useState(0)
  const [size, setSize] = useState(20)
  const [sort, setSort] = useState<FileSort>(initialSort)
  const [revision, setRevision] = useState(0)
  const [data, setData] = useState<AnalysisFilesPage | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError("")
    setData(null)
    getAnalysisFiles(id, page, size, sort, controller.signal).then((result) => {
      if (controller.signal.aborted) return
      if (import.meta.env.DEV) console.log("Analysis files API response", result)
      if (result.totalPages > 0 && page >= result.totalPages) {
        setPage(result.totalPages - 1)
        return
      }
      if (result.totalPages === 0 && page > 0) {
        setPage(0)
        return
      }
      setData(result)
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Files could not be loaded.")
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [id, page, size, sort, revision])

  return <div className="space-y-4">
    <div className="flex flex-wrap items-end gap-3">
      <label className="control-label">Sort by
        <select className="input" value={sort} onChange={(event) => { setPage(0); setSort(event.target.value as FileSort) }}>
          <option value="priority">Priority</option>
          <option value="remediation">Remediation effort</option>
          <option value="path">File path</option>
        </select>
      </label>
      <label className="control-label">Per page
        <select className="input" value={size} onChange={(event) => { setPage(0); setSize(Number(event.target.value)) }}>
          {[20, 50, 100].map((value) => <option key={value} value={value}>{value}</option>)}
        </select>
      </label>
    </div>
    <Info2>Review priority may be heuristic. A missing risk score is shown as unavailable.</Info2>
    {loading ? <p role="status" className="text-sm text-fg2">Loading files…</p> : error ?
      <ErrorState title="Files unavailable" desc={error} actions={<Button size="sm" onClick={() => setRevision((value) => value + 1)}>Retry</Button>} /> :
      !data?.items.length ? <Empty icon={<FileText size={24} />} title="No files returned" desc="The backend returned no files for this analysis." /> :
      <div className="s1 overflow-x-auto">
        <table className="tbl min-w-[900px]">
          <thead><tr><th>File path</th><th>Language</th><th>Review priority</th><th>Risk score</th><th>Adjusted effort</th><th>Complexity</th><th>Code smells</th><th>Commits · 90d</th></tr></thead>
          <tbody>{data.items.map((file) => <tr key={file.fileId}>
            <td className="mono break-all text-xs font-semibold text-fg"><Link className="text-accent underline decoration-transparent hover:decoration-current" to={`/app/files/${file.fileId}?view=${viewKey}`}>{file.path}</Link></td>
            <td className="text-xs">{file.language ?? "Unavailable"}</td>
            <td><div>{file.risk?.priority ?? "Unavailable"}</div>
              {file.risk?.priorityStatus && <div className="text-xs text-fg3">{file.risk.priorityStatus === "HEURISTIC" ? "Heuristic" : file.risk.priorityStatus}</div>}
            </td>
            <td className="mono text-xs">{metric(file.risk?.riskScore)}</td>
            <td className="mono text-xs">{metric(file.remediation?.adjustedMinutes, " min")}</td>
            <td className="mono text-xs">{metric(file.metrics?.sonar?.complexity)}</td>
            <td className="mono text-xs">{metric(file.metrics?.sonar?.codeSmells)}</td>
            <td className="mono text-xs">{metric(file.metrics?.git?.commits90d)}</td>
          </tr>)}</tbody>
        </table>
      </div>}
    {!loading && !error && data && data.totalPages > 0 && <div className="flex flex-wrap items-center justify-between gap-3">
      <span className="text-xs text-fg3">Page {data.page + 1} of {data.totalPages} · {data.totalElements.toLocaleString()} files</span>
      <div className="flex gap-2">
        <Button size="sm" variant="secondary" disabled={page === 0} onClick={() => setPage((value) => Math.max(0, value - 1))}>Previous</Button>
        <Button size="sm" variant="secondary" disabled={page + 1 >= data.totalPages} onClick={() => setPage((value) => value + 1)}>Next</Button>
      </div>
    </div>}
  </div>
}
