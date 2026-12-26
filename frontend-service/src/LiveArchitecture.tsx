import { useEffect, useMemo, useState } from "react"
import { Network } from "lucide-react"
import { getAnalysisDependencies, type AnalysisDependencies } from "./api/analysis"
import { useSelectedAnalysisId } from "./selectedAnalysis"
import { Button, Card, CardTitle, Empty, ErrorState, Info2, PageHeader } from "./ui"

type GraphNode = AnalysisDependencies["nodes"][number]
const pageSize = 32

function number(value: number | null | undefined) {
  return typeof value === "number" && Number.isFinite(value) ? value.toLocaleString() : "Unavailable"
}

export default function LiveArchitecture() {
  const id = useSelectedAnalysisId()
  return <>
    <PageHeader eyebrow="Explore / architecture" title="Architecture intelligence"
      desc="Explore directed file dependencies for the selected analysis."
      actions={<Button variant="secondary" to="/app/overview">Back to results</Button>} />
    {id === null ? <Empty icon={<Network size={24} />} title="No analysis selected"
      desc="Choose a completed analysis from History to view its dependency graph."
      cta={<Button to="/app/history">Open analysis history</Button>} /> :
      <GraphForAnalysis key={id} id={id} />}
  </>
}

function GraphForAnalysis({ id }: { id: number }) {
  const [data, setData] = useState<AnalysisDependencies | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [revision, setRevision] = useState(0)
  const [selected, setSelected] = useState<number | null>(null)
  const [neighborhood, setNeighborhood] = useState(false)
  const [page, setPage] = useState(0)
  const [query, setQuery] = useState("")
  const [cyclesOnly, setCyclesOnly] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError("")
    setData(null)
    getAnalysisDependencies(id, controller.signal).then((result) => {
      if (!controller.signal.aborted) setData(result)
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Dependencies could not be loaded.")
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [id, revision])

  const nodes = useMemo(() => data?.nodes ?? [], [data])
  const edges = useMemo(() => data?.edges ?? [], [data])
  const nodeMap = useMemo(() => new Map(nodes.map((node) => [node.fileId, node])), [nodes])
  const cycleIds = useMemo(() => {
    const ids = new Set<number>()
    edges.filter((edge) => edge.cyclic === true).forEach((edge) => {
      ids.add(edge.sourceFileId)
      ids.add(edge.targetFileId)
    })
    return ids
  }, [edges])
  const filtered = useMemo(() => nodes.filter((node) =>
    (!query || node.path.toLowerCase().includes(query.toLowerCase())) &&
    (!cyclesOnly || cycleIds.has(node.fileId))
  ), [nodes, query, cyclesOnly, cycleIds])
  const pages = Math.ceil(filtered.length / pageSize)
  const currentPage = Math.min(page, Math.max(0, pages - 1))
  const selectedNode = selected === null ? undefined : nodeMap.get(selected)
  const outgoing = edges.filter((edge) => edge.sourceFileId === selected)
  const incoming = edges.filter((edge) => edge.targetFileId === selected)
  const focused = neighborhood && !!selectedNode
  const neighborIds = new Set<number>()
  if (focused) {
    for (const edge of [...outgoing, ...incoming]) {
      if (cyclesOnly && edge.cyclic !== true) continue
      neighborIds.add(edge.sourceFileId)
      neighborIds.add(edge.targetFileId)
    }
    neighborIds.delete(selected!)
  }
  const visible = focused
    ? [selectedNode!, ...nodes.filter((node) => neighborIds.has(node.fileId))]
    : filtered.slice(currentPage * pageSize, (currentPage + 1) * pageSize)
  const radius = focused ? Math.max(170, neighborIds.size * 28 / (2 * Math.PI)) : 205
  const width = focused ? Math.max(640, radius * 2 + 70) : 640
  const height = focused ? Math.max(510, radius * 2 + 70) : 510
  const positions = new Map(visible.map((node, index) => {
    if (focused && index === 0) return [node.fileId, { x: width / 2, y: height / 2, index }]
    const ringIndex = focused ? index - 1 : index
    const ringCount = focused ? neighborIds.size : visible.length
    const angle = 2 * Math.PI * ringIndex / Math.max(ringCount, 1) - Math.PI / 2
    return [node.fileId, { x: width / 2 + radius * Math.cos(angle), y: height / 2 + radius * Math.sin(angle), index }]
  }))
  const visibleEdges = edges.filter((edge) => positions.has(edge.sourceFileId) && positions.has(edge.targetFileId) &&
    (!cyclesOnly || edge.cyclic === true) &&
    (!focused || edge.sourceFileId === selected || edge.targetFileId === selected))

  function selectNode(node: GraphNode) {
    setSelected(node.fileId)
    setNeighborhood(true)
  }

  function browseAll() {
    setNeighborhood(false)
    setSelected(null)
  }

  function relationships(items: typeof edges, direction: "incoming" | "outgoing") {
    if (!items.length) return <p className="text-xs text-fg3">No relationships returned.</p>
    return <div className="max-h-64 space-y-2 overflow-y-auto">{items.map((edge) => {
      const target = nodeMap.get(direction === "incoming" ? edge.sourceFileId : edge.targetFileId)
      return <div key={edge.dependencyId}>
        {target ? <button type="button" className="architecture-relation w-full text-left" onClick={() => selectNode(target)}>
          <span className="mono break-all">{target.path}</span>
        </button> : <p className="text-xs text-fg3">File #{direction === "incoming" ? edge.sourceFileId : edge.targetFileId}</p>}
        <div className="mt-1 text-xs text-fg3">{number(edge.dependencyCount)} dependencies
          {edge.cyclic === true ? " · Cyclic" : ""}</div>
      </div>
    })}</div>
  }

  if (loading) return <p role="status" className="text-sm text-fg2">Loading dependency graph…</p>
  if (error) return <ErrorState title="Dependency graph unavailable" desc={error}
    actions={<Button size="sm" onClick={() => setRevision((value) => value + 1)}>Retry</Button>} />
  if (!nodes.length) return <Empty icon={<Network size={24} />} title="No graph nodes returned"
    desc="This analysis has no file nodes available in the dependency response." />

  return <div className="space-y-4">
    <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
      {[
        ["Analysis", `#${id}`],
        ["File nodes", number(data?.totalNodes)],
        ["Dependency edges", number(data?.totalEdges)],
        ["Cyclic edges", number(edges.filter((edge) => edge.cyclic === true).length)],
      ].map(([label, value]) => <div key={label} className="border-l border-line pl-4">
        <div className="text-xs text-fg3">{label}</div><div className="mt-1 text-xl font-semibold">{value}</div>
      </div>)}
    </div>
    <div className="flex flex-wrap items-end gap-3">
      <label className="control-label">Find file
        <input className="input" value={query} placeholder="Search file paths" onChange={(event) => { setQuery(event.target.value); setPage(0); browseAll() }} />
      </label>
      <Button variant="secondary" size="sm" selected={cyclesOnly}
        onClick={() => { setCyclesOnly(!cyclesOnly); setPage(0); browseAll() }}>Cycles only</Button>
      {focused && <Button variant="secondary" size="sm" onClick={browseAll}>Browse all files</Button>}
    </div>
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_304px]">
      <div className="min-w-0 space-y-3">
        <div className="architecture-stage overflow-hidden rounded-2xl border border-linestrong">
          <div className="px-5 pt-4 text-xs font-semibold text-[#ded1f2]">{focused ? "SELECTED FILE CONNECTIONS" : "REPOSITORY DEPENDENCIES"}</div>
          {!visible.length ? <p className="p-8 text-sm text-[#ded1f2]">No files match these filters.</p> :
            <svg viewBox={`0 0 ${width} ${height}`} className="block w-full" aria-label="Directed file dependency graph">
              <defs>
                <marker id="dependency-arrow" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
                  <path d="M0 0 L6 3 L0 6 Z" fill="#bfa8df" />
                </marker>
                <marker id="cycle-arrow" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
                  <path d="M0 0 L6 3 L0 6 Z" fill="#edaa70" />
                </marker>
              </defs>
              {visibleEdges.map((edge) => {
                const from = positions.get(edge.sourceFileId)!
                const to = positions.get(edge.targetFileId)!
                const active = selected === null || edge.sourceFileId === selected || edge.targetFileId === selected
                const dx = to.x - from.x, dy = to.y - from.y
                const length = Math.hypot(dx, dy) || 1
                const ux = dx / length, uy = dy / length
                const d = length === 1
                  ? `M ${from.x - 8} ${from.y - 8} c -28 -30 44 -30 16 0`
                  : `M ${from.x + ux * 13} ${from.y + uy * 13} Q ${(from.x + to.x) / 2 - uy * 10} ${(from.y + to.y) / 2 + ux * 10} ${to.x - ux * 15} ${to.y - uy * 15}`
                return <path key={edge.dependencyId} d={d} fill="none" stroke={edge.cyclic ? "#edaa70" : "#bfa8df"}
                  strokeWidth={active ? 1.8 : 1} opacity={active ? 0.75 : 0.16}
                  markerEnd={`url(#${edge.cyclic ? "cycle-arrow" : "dependency-arrow"})`} />
              })}
              {visible.map((node) => {
                const position = positions.get(node.fileId)!
                return <g key={node.fileId} role="button" tabIndex={0} aria-label={node.path}
                  aria-pressed={selected === node.fileId} onClick={() => selectNode(node)}
                  onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); selectNode(node) } }}
                  className="cursor-pointer">
                  <title>{node.path}</title>
                  <circle cx={position.x} cy={position.y} r={11} fill={selected === node.fileId ? "#bfa8df" : "#7043b0"}
                    stroke={cycleIds.has(node.fileId) ? "#edaa70" : "#bfa8df"} strokeWidth={2} />
                  <text x={position.x} y={position.y + 3.5} fontSize={9} textAnchor="middle"
                    fill={selected === node.fileId ? "#1a1428" : "#fff"}>{focused && position.index === 0 ? "S" : position.index + 1}</text>
                </g>
              })}
            </svg>}
          <div className="flex flex-wrap gap-4 border-t border-[#bfa8df]/20 px-5 py-3 text-xs text-[#bfa8df]">
            <span>→ Directed dependency</span><span className="text-[#edaa70]">● Cyclic relationship</span>
          </div>
        </div>
        <Info2>{focused
          ? "S marks the selected file. Its direct dependencies and dependents are shown across all pages. Select another file to explore its connections."
          : "Select a file to show all its direct connections, including files on other pages."}</Info2>
        {!focused && pages > 0 && <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs text-fg3">Page {currentPage + 1} of {pages} · {filtered.length.toLocaleString()} matching files</span>
          <div className="flex gap-2">
            <Button size="sm" variant="secondary" disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>Previous</Button>
            <Button size="sm" variant="secondary" disabled={currentPage + 1 >= pages} onClick={() => setPage(currentPage + 1)}>Next</Button>
          </div>
        </div>}
      </div>
      <div className="space-y-4">
        <Card>
          <CardTitle title="File inspector" />
          {selectedNode ? <>
            <p className="mono break-all text-sm font-semibold">{selectedNode.path}</p>
            <p className="mt-2 text-xs text-fg3">SCC size · {number(selectedNode.sccSize)}</p>
            <div className="mt-4 space-y-4">
              <div><h3 className="mb-2 text-sm font-semibold">Dependencies · {outgoing.length}</h3>{relationships(outgoing, "outgoing")}</div>
              <div><h3 className="mb-2 text-sm font-semibold">Dependents · {incoming.length}</h3>{relationships(incoming, "incoming")}</div>
              <Button size="sm" variant="secondary" to={`/app/files/${selectedNode.fileId}`}>Open file details</Button>
            </div>
          </> : <p className="text-sm text-fg2">Select a graph node or file below to inspect its relationships.</p>}
        </Card>
        <Card>
          <CardTitle title={focused ? "Selected file and connections" : "Files on this page"} />
          <div className="max-h-80 space-y-1 overflow-y-auto">{visible.map((node, index) =>
            <button key={node.fileId} type="button" onClick={() => selectNode(node)}
              aria-pressed={selected === node.fileId}
              className={`architecture-relation w-full text-left ${selected === node.fileId ? "selection-active" : ""}`}>
              <span className="text-xs text-fg3">{focused && index === 0 ? "S" : index + 1}</span><span className="mono break-all">{node.path}</span>
            </button>)}</div>
        </Card>
      </div>
    </div>
  </div>
}
