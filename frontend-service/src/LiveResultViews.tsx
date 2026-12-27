import { useEffect, useState, type ReactNode } from "react"
import { useParams } from "react-router"
import { FileText } from "lucide-react"
import { getAnalyses, getAnalysis, getAnalysisResult, type AnalysisView, type AnalysisResult } from "./api/analysis"
import { selectAnalysis, useSelectedAnalysisId } from "./selectedAnalysis"
import { Button, Card, CardTitle, Empty, ErrorState, Info2, PageHeader } from "./ui"

export function UnavailableFeature({ title, children }: { title: string; children: ReactNode }) {
  return <Empty icon={<FileText size={24} />} title={title} desc="This feature has no integrated analysis API."
    cta={<><p className="max-w-md text-sm text-fg2">{children}</p><Button variant="secondary" to="/app/overview">Open results</Button></>} />
}

export function PrototypeWorkspace({ children }: { children: ReactNode }) {
  return <div className="space-y-4">
    <Info2>This workspace can contain prototype data and is separate from the selected analysis results.</Info2>
    {children}
  </div>
}

export function AnalysisRecord() {
  const { id: raw } = useParams()
  const id = Number(raw)
  if (!raw || !/^\d+$/.test(raw) || !Number.isSafeInteger(id) || id <= 0)
    return <UnavailableFeature title="Analysis record unavailable">Choose a real analysis from History.</UnavailableFeature>
  return <RecordForId key={id} id={id} />
}

function RecordForId({ id }: { id: number }) {
  const [data, setData] = useState<AnalysisView | null>(null)
  const [error, setError] = useState("")
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setData(null)
    setError("")
    getAnalysis(id, controller.signal).then((result) => {
      if (!controller.signal.aborted) setData(result)
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Analysis unavailable.")
    })
    return () => controller.abort()
  }, [id, revision])
  return <>
    <PageHeader title={`Analysis #${id}`} actions={<Button variant="secondary" to="/app/history">Analysis history</Button>} />
    {error ? <ErrorState title="Analysis unavailable" desc={error}
      actions={<Button onClick={() => setRevision((value) => value + 1)}>Retry</Button>} /> :
      !data ? <p role="status">Loading analysis…</p> : <Card>
        <CardTitle title={data.repository} q={`${data.branch} · ${data.commitSha ?? "Commit unavailable"}`} />
        <p className="text-sm">Status · {data.status}</p>
        <div className="mt-4 flex flex-wrap gap-2">
          <Button to="/app/monitor" onClick={() => selectAnalysis(id)}>View progress</Button>
          {data.status === "COMPLETED" && <Button variant="secondary" to="/app/overview" onClick={() => selectAnalysis(id)}>View results</Button>}
        </div>
      </Card>}
  </>
}

export function CompareAnalyses() {
  const selected = useSelectedAnalysisId()
  const [options, setOptions] = useState<AnalysisView[]>([])
  const [left, setLeft] = useState<number | null>(selected)
  const [right, setRight] = useState<number | null>(null)
  const [results, setResults] = useState<[AnalysisResult, AnalysisResult] | null>(null)
  const [error, setError] = useState("")
  const [loading, setLoading] = useState(true)
  const [comparing, setComparing] = useState(false)
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError("")
    async function load() {
      const items: AnalysisView[] = []
      let page = 0, pages = 1
      do {
        const result = await getAnalyses(page, 100, controller.signal)
        if (controller.signal.aborted) return
        items.push(...result.items.filter((item) => item.status === "COMPLETED"))
        pages = result.totalPages
        page += 1
      } while (page < pages)
      setOptions(items)
    }
    void load().catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "History unavailable.")
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [revision])
  useEffect(() => {
    setResults(null)
    setComparing(false)
    if (left === null || right === null || left === right) return
    const controller = new AbortController()
    setComparing(true)
    setError("")
    Promise.all([getAnalysisResult(left, controller.signal), getAnalysisResult(right, controller.signal)]).then((pair) => {
      if (!controller.signal.aborted) setResults(pair)
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Assessments unavailable.")
    }).finally(() => { if (!controller.signal.aborted) setComparing(false) })
    return () => controller.abort()
  }, [left, right, revision])
  const metrics = [
    ["Total debt (min)", "totalTdMinutes"], ["Base effort (min)", "baseRemediationMinutes"],
    ["Adjusted effort (min)", "adjustedRemediationMinutes"], ["Production LOC", "projectNcloc"],
  ] as const
  const format = (value: number | null | undefined) => typeof value === "number" && Number.isFinite(value) ? value.toLocaleString() : "Unavailable"
  return <>
    <PageHeader title="Compare analyses" desc="Compare measured debt for two completed analyses." />
    <Card>
      <div className="flex flex-wrap gap-4">{[["Baseline", left, setLeft], ["Comparison", right, setRight]].map(([label, value, setter]) =>
        <label key={label as string} className="control-label">{label as string}
          <select className="input max-w-full" value={(value as number | null) ?? ""} disabled={loading}
            onChange={(event) => (setter as typeof setLeft)(event.target.value ? Number(event.target.value) : null)}>
            <option value="">Choose analysis</option>
            {options.map((item) => <option key={item.id} value={item.id}>#{item.id} · {item.repository} · {item.branch} · {item.commitSha?.slice(0, 8)}</option>)}
          </select>
        </label>)}</div>
      {left !== null && left === right && <Info2>Choose two different analyses.</Info2>}
      {loading && <p role="status">Loading analyses…</p>}
      {comparing && <p role="status">Loading assessments…</p>}
      {error && <ErrorState title="Comparison unavailable" desc={error}
        actions={<Button onClick={() => setRevision((value) => value + 1)}>Retry</Button>} />}
      {results && <div className="mt-4 overflow-x-auto"><table className="tbl">
        <thead><tr><th>Metric</th><th>#{left}</th><th>#{right}</th></tr></thead>
        <tbody>{metrics.map(([label, key]) => <tr key={key}><td>{label}</td>
          <td>{format(results[0].assessment?.technicalDebt?.[key])}</td><td>{format(results[1].assessment?.technicalDebt?.[key])}</td>
        </tr>)}</tbody>
      </table></div>}
    </Card>
  </>
}
