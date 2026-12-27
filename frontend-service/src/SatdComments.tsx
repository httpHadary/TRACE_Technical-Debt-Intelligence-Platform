import { useEffect, useMemo, useState } from "react"
import { MessageSquare } from "lucide-react"
import { getAnalysisComments, getAnalysisFiles, satdTypes, type AnalysisCommentsPage } from "./api/analysis"
import { useSelectedAnalysisId } from "./selectedAnalysis"
import { Button, Card, CardTitle, Empty, ErrorState, Info2, PageHeader } from "./ui"

type FileOption = { id: number; path: string }

export default function SatdComments() {
  const id = useSelectedAnalysisId()
  return <>
    <PageHeader eyebrow="Analysis results" title="SATD comments"
      desc="Self-admitted technical debt identified in the selected analysis."
      actions={<Button variant="secondary" to="/app/overview">Back to results</Button>} />
    {id === null ? <Empty icon={<MessageSquare size={24} />} title="No analysis selected"
      desc="Select a completed analysis from History to view comments."
      cta={<Button to="/app/history">Open analysis history</Button>} /> :
      <CommentsForAnalysis key={id} id={id} />}
  </>
}

function CommentsForAnalysis({ id }: { id: number }) {
  const [page, setPage] = useState(0)
  const [size, setSize] = useState(20)
  const [type, setType] = useState("")
  const [fileId, setFileId] = useState<number | null>(null)
  const [search, setSearch] = useState("")
  const [data, setData] = useState<AnalysisCommentsPage | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [revision, setRevision] = useState(0)
  const [files, setFiles] = useState<FileOption[]>([])
  const [fileError, setFileError] = useState("")
  const [filesLoading, setFilesLoading] = useState(true)
  const [fileRevision, setFileRevision] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setFilesLoading(true)
    setFileError("")
    async function loadFiles() {
      const options: FileOption[] = []
      let current = 0
      let pages = 1
      do {
        const result = await getAnalysisFiles(id, current, 100, "path", controller.signal)
        if (controller.signal.aborted) return
        options.push(...result.items.map((file) => ({ id: file.fileId, path: file.path })))
        pages = result.totalPages
        current += 1
      } while (current < pages)
      setFiles(options)
    }
    void loadFiles().catch((failure: unknown) => {
      if (!controller.signal.aborted) setFileError(failure instanceof Error ? failure.message : "File options could not be loaded.")
    }).finally(() => { if (!controller.signal.aborted) setFilesLoading(false) })
    return () => controller.abort()
  }, [id, fileRevision])

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError("")
    setData(null)
    getAnalysisComments(id, page, size, fileId, type, controller.signal).then((result) => {
      if (controller.signal.aborted) return
      if (page > 0 && page >= result.totalPages) {
        setPage(Math.max(0, result.totalPages - 1))
        return
      }
      setData(result)
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Comments could not be loaded.")
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [id, page, size, fileId, type, revision])

  const visible = useMemo(() => {
    const query = search.trim().toLowerCase()
    return (data?.items ?? []).filter((item) => !query ||
      [item.commentText, item.path, item.satdType].some((value) => value?.toLowerCase().includes(query)))
  }, [data, search])

  function filterFile(value: number | null) {
    setFileId(value)
    setPage(0)
    setSearch("")
  }

  return <div className="space-y-4">
    <Card>
      <CardTitle title={`Analysis #${id}`} q="Filter comments by type or file." />
      <div className="flex flex-wrap items-end gap-3">
        <label className="control-label">Type
          <select className="input" value={type} onChange={(event) => { setType(event.target.value); setPage(0); setSearch("") }}>
            <option value="">All types</option>
            {satdTypes.map((value) => <option key={value} value={value}>{value}</option>)}
          </select>
        </label>
        <label className="control-label">File
          <select className="input max-w-full" value={fileId ?? ""} disabled={filesLoading || !!fileError}
            onChange={(event) => filterFile(event.target.value ? Number(event.target.value) : null)}>
            <option value="">{filesLoading ? "Loading files…" : "All files"}</option>
            {files.map((file) => <option key={file.id} value={file.id}>{file.path}</option>)}
          </select>
        </label>
        <label className="control-label">Search this page
          <input className="input" value={search} placeholder="Comment or file path" onChange={(event) => setSearch(event.target.value)} />
        </label>
        <label className="control-label">Per page
          <select className="input" value={size} onChange={(event) => { setSize(Number(event.target.value)); setPage(0); setSearch("") }}>
            {[20, 50, 100].map((value) => <option key={value} value={value}>{value}</option>)}
          </select>
        </label>
      </div>
      <div className="mt-3"><Info2>Search applies only to the loaded page. Type and file filters apply across the analysis.</Info2></div>
      {fileError && <div className="mt-3"><ErrorState title="File filter unavailable" desc={fileError}
        actions={<Button size="sm" onClick={() => setFileRevision((value) => value + 1)}>Retry file list</Button>} /></div>}
    </Card>
    {loading ? <p role="status" className="text-sm text-fg2">Loading SATD comments…</p> :
      error ? <ErrorState title="Comments unavailable" desc={error}
        actions={<Button size="sm" onClick={() => setRevision((value) => value + 1)}>Retry</Button>} /> :
      !visible.length ? <Empty icon={<MessageSquare size={24} />}
        title={search ? "No matches on this page" : "No comments returned"}
        desc={search ? "Clear the page search or move to another page." : "No SATD comments match the current filters."}
        cta={search ? <Button variant="secondary" onClick={() => setSearch("")}>Clear search</Button> :
          <Button variant="secondary" onClick={() => { setType(""); filterFile(null) }}>Clear filters</Button>} /> :
      <div className="space-y-3">{visible.map((comment) => <Card key={comment.commentId}>
        <CardTitle title={comment.path} q={`${comment.satdType ?? "Type unavailable"} · Lines ${comment.lineStart ?? "Unavailable"} – ${comment.lineEnd ?? "Unavailable"}`} />
        <p className="whitespace-pre-wrap break-words text-sm">{comment.commentText ?? "Comment text unavailable"}</p>
        <p className="mt-3 text-xs text-fg3">Confidence · {typeof comment.confidence === "number" ? comment.confidence.toLocaleString(undefined, { maximumFractionDigits: 3 }) : "Unavailable"}
          {" · "}Model · {comment.modelVersion ?? "Unavailable"}</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button size="sm" variant="secondary" to={`/app/files/${comment.fileId}`}>Open file details</Button>
          <Button size="sm" variant="secondary" onClick={() => filterFile(comment.fileId)}>Filter to this file</Button>
        </div>
      </Card>)}</div>}
    {!loading && !error && data && data.totalPages > 0 && <div className="flex flex-wrap items-center justify-between gap-3">
      <span className="text-xs text-fg3">Page {data.page + 1} of {data.totalPages} · {data.totalElements.toLocaleString()} comments
        {search && ` · ${visible.length} matches on this page`}</span>
      <div className="flex gap-2">
        <Button size="sm" variant="secondary" disabled={page === 0} onClick={() => { setPage(page - 1); setSearch("") }}>Previous</Button>
        <Button size="sm" variant="secondary" disabled={page + 1 >= data.totalPages} onClick={() => { setPage(page + 1); setSearch("") }}>Next</Button>
      </div>
    </div>}
  </div>
}
