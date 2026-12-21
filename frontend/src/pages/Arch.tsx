import { useRepositoryData } from "../RepositoryData"
import { useEffect, useMemo, useState } from "react"
import { useSearchParams } from "react-router"
import {
  Box,
  Network,
  GitBranch,
  Scan,
  RotateCcw,
  Plus,
  Minus,
  Move,
  Orbit,
  ArrowUpRight,
  ArrowDownRight,
  Activity,
  SlidersHorizontal,
  X,
  CircleDot,
  Layers,
  Focus,
  ShieldCheck,
} from "lucide-react"
import ArchitectureScene, {
  ArchitectureLegend,
} from "../ArchitectureScene"
import {
  PageHeader,
  Card,
  RiskBadge,
  Select,
  SearchBox,
  Tabs,
  Button,
  SrcList,
  Meter,
  StatusBadge,
} from "../ui"

export function Architecture({ files }: { files?: boolean }) {
  const { repository, debts, archNodes, architectureEdges, spatialNodes, cycleIds, repositoryFilePath, text } = useRepositoryData()

  const [params] = useSearchParams()
  const requestedNode = params.get("node") ?? params.get("file")
  const [selected, setSelected] = useState<string | null>(
    spatialNodes.some((node) => node.id === requestedNode)
      ? requestedNode
      : text("PaymentService"),
  )
  const [query, setQuery] = useState("")
  const [risk, setRisk] = useState("All")
  const [module, setModule] = useState("All")
  const [view, setView] = useState(files ? "File graph" : "Software map")
  const [dimension, setDimension] = useState(
    params.get("view") === "2d" ? "2D dependency map" : "3D topology",
  )
  useEffect(() => {
    if (params.get("view") === "2d") setDimension("2D dependency map")
    const file = params.get("file")
    if (file && spatialNodes.some((node) => node.id === file)) setSelected(file)
  }, [params.toString()])
  const [mode, setMode] = useState("Relationships")
  const [cycles, setCycles] = useState(true)
  const [hotspots, setHotspots] = useState(true)
  const [pulse, setPulse] = useState(true)
  const [analysis, setAnalysis] = useState(false)
  const [metric, setMetric] = useState("Risk")
  const [satd, setSatd] = useState(false)
  const [command, setCommand] = useState({ action: "reset", serial: 0 })
  const act = (action: string) =>
    setCommand((previous) => ({ action, serial: previous.serial + 1 }))
  const node = archNodes.find((item) => item.id === selected)
  const structural = spatialNodes.find((item) => item.id === selected)
  const debt = debts.find((item) => item.id === node?.debt)
  const dependencies = architectureEdges
    .filter(([from]) => from === selected)
    .map(([, to]) => to)
  const dependents = architectureEdges
    .filter(([, to]) => to === selected)
    .map(([from]) => from)
  const subtree = new Set<string>(selected ? [selected] : [])
  const collect = (id: string) => {
    architectureEdges
      .filter(([from]) => from === id)
      .forEach(([, to]) => {
        if (!subtree.has(to)) {
          subtree.add(to)
          collect(to)
        }
      })
  }
  if (node && selected) collect(selected)
  const childNodes = spatialNodes.filter(
    (item) =>
      selected === text("payment-service") ||
      item.module === selected ||
      subtree.has(item.id),
  )
  const related = new Set(
    selected
      ? [
          selected,
          ...(mode === "Dependents" ? [] : dependencies),
          ...(mode === "Dependencies" ? [] : dependents),
          ...(!node || mode === "Subtree"
            ? childNodes.map((item) => item.id)
            : []),
          ...(node ? [node.cl, text("payment-service")] : []),
        ]
      : spatialNodes.map((item) => item.id),
  )
  const visible = useMemo(
    () =>
      new Set(
        spatialNodes
          .filter((item) => {
            const file = archNodes.find((entry) => entry.id === item.id)
            if (view === "File graph" && !file) return false
            if (
              module !== "All" &&
              item.id !== text("payment-service") &&
              item.module !== module
            )
              return false
            if (risk !== "All" && file && file.risk !== risk) return false
            if (
              satd &&
              file &&
              !debts
                .find((entry) => entry.id === file.debt)
                ?.src.includes("SATD")
            )
              return false
            if (query && !item.id.toLowerCase().includes(query.toLowerCase()))
              return false
            if (mode !== "Relationships" && selected) {
              if (mode === "Subtree")
                return (
                  childNodes.some((child) => child.id === item.id) ||
                  item.id === text("payment-service")
                )
              return related.has(item.id)
            }
            return true
          })
          .map((item) => item.id),
      ),
    [view, module, risk, satd, query, mode, selected],
  )
  const select = (id: string) => {
    setSelected(id)
    setQuery("")
  }
  const reset = () => {
    setSelected(null)
    setMode("Relationships")
    setRisk("All")
    setModule("All")
    setQuery("")
    setSatd(false)
    act("reset")
  }
  const relationships = (ids: string[]) =>
    ids.length ? (
      ids.map((id) => (
        <button
          key={id}
          onClick={() => select(id)}
          className="architecture-relation"
        >
          <CircleDot size={12} />
          <span className="mono truncate">{id}</span>
          <ArrowUpRight size={13} className="ml-auto shrink-0 text-fg3" />
        </button>
      ))
    ) : (
      <p className="py-2 text-xs text-fg3">
        No direct relationships in this snapshot
      </p>
    )
  return (
    <>
      <PageHeader
        eyebrow="Explore / architecture"
        title={files ? "Repository files" : "Architecture intelligence"}
        desc="Understand the structure. Follow the dependencies. Find the debt"
        actions={
          <Tabs
            items={["Software map", "File graph"]}
            value={view}
            onChange={setView}
          />
        }
      />
      <div className="architecture-summary mb-6 grid grid-cols-2 gap-4 md:grid-cols-4">
        {[
          ["Repository", text("payment-service"), text("main · AN-042")],
          ["Structural modules", "06", "Connected architecture domains"],
          [
            "Artifacts in view",
            String(archNodes.length).padStart(2, "0"),
            `Focused dependency graph · ${repository.files} total files`,
          ],
          ["Architecture cycle", "01", "3 files · layering violation"],
        ].map(([label, value, description], index) => (
          <div key={label} className="border-l border-line pl-4">
            <div className="mb-1 text-[11px] text-fg3">{label}</div>
            <div
              className={`${
                index === 0 ? "mono text-sm" : "text-[24px]"
              } font-semibold ${index === 3 ? "text-high" : "text-fg"}`}
            >
              {value}
            </div>
            <div className="mt-1 text-[10px] text-fg3">{description}</div>
          </div>
        ))}
      </div>
      <div className="mb-4 flex flex-wrap items-end gap-2">
        <SearchBox
          value={query}
          onChange={setQuery}
          placeholder="Find a file or module…"
        />
        <Select
          label="Module"
          value={module}
          onChange={setModule}
          options={[
            "All",
            ...spatialNodes
              .filter((item) => item.type === "module")
              .map((item) => item.id),
          ]}
        />
        <Select
          label="Risk"
          value={risk}
          onChange={setRisk}
          options={["All", "Critical", "High", "Medium", "Low"]}
        />
        <div className="ml-auto flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="secondary"
            selected={hotspots}
            onClick={() => setHotspots(!hotspots)}
          >
            <Scan size={14} />
            Hotspots
          </Button>
          <Button
            size="sm"
            variant="secondary"
            selected={cycles}
            onClick={() => setCycles(!cycles)}
          >
            <Orbit size={14} />
            Cycles
          </Button>
          <Button
            size="sm"
            variant="secondary"
            selected={analysis}
            onClick={() => setAnalysis(!analysis)}
          >
            <SlidersHorizontal size={14} />
            Analysis
          </Button>
        </div>
      </div>
      {analysis && (
        <Card
          level={3}
          className="mb-4 flex flex-wrap items-center gap-3 !rounded-2xl !p-3"
        >
          <span className="eyebrow">Analytical lens</span>
          <Select
            label="Overlay"
            value={metric}
            onChange={setMetric}
            options={[
              "Risk",
              "Impact",
              "Effort",
              "Complexity",
              "Churn",
              "Bugs",
              "Code smells",
            ]}
          />
          <Button
            variant="secondary"
            size="sm"
            selected={satd}
            onClick={() => setSatd(!satd)}
          >
            SATD only
          </Button>
          <span className="text-xs text-fg2">
            Illumination intensity encodes {metric.toLowerCase()}. Select an
            artifact for exact values
          </span>
        </Card>
      )}
      <div className="architecture-workspace grid gap-4 xl:grid-cols-[minmax(0,1fr)_304px]">
        <div className="architecture-stage relative min-w-0 overflow-hidden rounded-2xl border border-linestrong">
          <div className="absolute inset-x-0 top-0 z-10 flex items-center justify-between gap-3 px-5 py-4 pointer-events-none">
            <div>
              <div className="flex items-center gap-2 text-xs font-semibold text-[#ded1f2]">
                <Box size={14} />
                REPOSITORY TOPOLOGY
                <span className="architecture-live" />
              </div>
              <div className="mono mt-1 text-[9px] tracking-wider text-[#8f84a8]">
                SPATIAL VIEW / {visible.size} NODES / DIRECTED DEPENDENCIES
              </div>
            </div>
            <span className="mono rounded-md border border-[#bfa8df]/20 px-2 py-1 text-[9px] text-[#bfa8df]">
              3D
            </span>
          </div>
          <ArchitectureScene
            selected={selected}
            onSelect={select}
            visible={visible}
            related={related}
            cycles={cycles}
            hotspots={hotspots}
            pulse={pulse}
            metric={analysis ? metric : "Risk"}
            command={command}
          />
          {!visible.size && (
            <div className="absolute left-1/2 top-1/2 z-10 -translate-x-1/2 -translate-y-1/2 text-center">
              <p className="mb-3 text-[#ded1f2]">
                No artifacts match these filters
              </p>
              <Button size="sm" variant="secondary" onClick={reset}>
                Clear filters
              </Button>
            </div>
          )}
          <div className="absolute left-4 top-20 z-10 flex flex-col gap-2 rounded-xl border border-[#bfa8df]/20 bg-[#1a1428]/70 p-1.5 backdrop-blur">
            <button
              className="architecture-tool"
              onClick={() => act("in")}
              aria-label="Zoom in"
            >
              <Plus size={16} />
            </button>
            <button
              className="architecture-tool"
              onClick={() => act("out")}
              aria-label="Zoom out"
            >
              <Minus size={16} />
            </button>
            <div className="h-px bg-[#bfa8df]/15" />
            <button
              className="architecture-tool"
              onClick={() => act("focus")}
              disabled={!selected}
              aria-label="Focus selected node"
            >
              <Focus size={16} />
            </button>
            <button
              className="architecture-tool"
              onClick={reset}
              aria-label="Reset view and filters"
            >
              <RotateCcw size={15} />
            </button>
          </div>
          <div className="absolute bottom-16 left-5 z-10 flex max-w-[90%] flex-wrap items-center gap-x-4 gap-y-2 text-[10px] text-[#bfa8df]">
            <span className="flex items-center gap-1.5">
              <span className="architecture-legend-root" />
              Repository
            </span>
            <span className="flex items-center gap-1.5">
              <span className="architecture-legend-module" />
              Module
            </span>
            <span className="flex items-center gap-1.5">
              <span className="architecture-legend-file" />
              File / artifact
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-[#ff9f5a]" />
              Hotspot · see risk legend
            </span>
          </div>
          <div className="absolute inset-x-0 bottom-0 z-10 flex flex-wrap items-center justify-between gap-2 border-t border-[#bfa8df]/10 bg-[#160f23]/80 px-5 py-3 backdrop-blur">
            <div className="flex gap-4 text-[10px] text-[#a99abf]">
              <span className="flex items-center gap-1.5">
                <Move size={12} />
                Drag to pan
              </span>
              <span className="hidden items-center gap-1.5 sm:flex">
                <Orbit size={12} />
                Right-drag to orbit
              </span>
              <span>Scroll to zoom</span>
            </div>
            <button
              onClick={() => setPulse(!pulse)}
              className={`flex items-center gap-2 text-[10px] ${
                pulse ? "text-[#cfbde8]" : "text-[#8f84a8]"
              }`}
              aria-pressed={pulse}
            >
              <Activity size={13} />
              Dependency pulse {pulse ? "on" : "off"}
            </button>
          </div>
        </div>
        <div className="min-w-0 space-y-4">
          <Card level={3} className="architecture-inspector !rounded-2xl !p-5">
            <div className="mb-5 flex items-center justify-between">
              <span className="eyebrow flex items-center gap-2">
                <Layers size={13} />
                {node ? "File intelligence" : "Architecture intelligence"}
              </span>
              {selected && (
                <button
                  className="iconbtn !h-6 !w-6"
                  aria-label="Clear selection"
                  onClick={() => setSelected(null)}
                >
                  <X size={14} />
                </button>
              )}
            </div>
            {selected ? (
              <>
                <div className="mb-3 flex items-center gap-2 text-fg3">
                  <span className="rounded-lg border border-line bg-p7/20 p-2">
                    <Network size={18} className="text-accent" />
                  </span>
                  <span className="mono text-[10px] uppercase tracking-wider">
                    {structural?.type} · {node ? "Java" : "structural node"}
                  </span>
                </div>
                <h2 className="mono break-all text-base font-semibold">
                  {selected}
                  {node ? ".java" : ""}
                </h2>
                <div className="mono mt-2 break-all text-[10px] leading-relaxed text-fg3">
                  {node
                    ? repositoryFilePath(`${node.id}.java`)
                    : selected === text("payment-service")
                      ? text("northwind-eng / payment-service")
                      : `src/main/java/${selected}`}
                </div>
                {node ? (
                  <>
                    <div className="my-4 flex flex-wrap gap-2">
                      <RiskBadge risk={node.risk} />
                      {debt && <StatusBadge s={debt.status} />}
                    </div>
                    <div className="grid grid-cols-3 gap-x-2 gap-y-4 border-y border-line py-4">
                      {[
                        ["Issues", debt?.smells ?? 0],
                        ["Complexity", node.cx],
                        ["Churn", node.churn],
                        ["Impact", debt?.impact ?? "Low"],
                        ["Effort", debt?.effort ?? "Low"],
                        ["Bug fixes", debt?.bugfix ?? 0],
                      ].map(([label, value]) => (
                        <div key={label}>
                          <div className="text-[10px] text-fg3">{label}</div>
                          <div className="mono mt-1 text-sm font-semibold">
                            {value}
                          </div>
                        </div>
                      ))}
                    </div>
                    <div className="mb-1 mt-4 flex justify-between text-[10px]">
                      <span className="text-fg3">
                        Change activity · snapshot
                      </span>
                      <span className="mono">{node.churn}/100</span>
                    </div>
                    <Meter v={node.churn} />
                    <div className="mt-4 flex items-start gap-2 rounded-xl border border-line bg-deep/30 p-3">
                      <ShieldCheck
                        size={14}
                        className={
                          cycleIds.includes(node.id)
                            ? "text-high shrink-0"
                            : "text-ok shrink-0"
                        }
                      />
                      <div>
                        <div className="text-xs font-semibold">
                          {cycleIds.includes(node.id)
                            ? text("Layering violation · CY-01")
                            : "No detected architecture cycle"}
                        </div>
                        <p className="mt-1 text-[10px] text-fg3">
                          {debt
                            ? `Technical debt ${debt.id} · ${debt.hours}h estimated effort`
                            : "No open debt in this snapshot"}
                        </p>
                      </div>
                    </div>
                  </>
                ) : (
                  <div className="my-4 rounded-xl border border-line p-3">
                    <div className="text-2xl font-semibold">
                      {
                        childNodes.filter((item) =>
                          ["file", "leaf"].includes(item.type),
                        ).length
                      }
                    </div>
                    <div className="text-xs text-fg3">
                      Artifacts in this subtree
                    </div>
                  </div>
                )}
                <div className="mt-5 space-y-4">
                  {node ? (
                    <>
                      <div>
                        <div className="mb-2 flex items-center justify-between text-[11px] text-fg2">
                          <span className="flex items-center gap-1.5">
                            <ArrowUpRight size={13} />
                            Dependencies
                          </span>
                          <span className="mono text-fg3">
                            {dependencies.length}
                          </span>
                        </div>
                        {relationships(dependencies)}
                      </div>
                      <div>
                        <div className="mb-2 flex items-center justify-between text-[11px] text-fg2">
                          <span className="flex items-center gap-1.5">
                            <ArrowDownRight size={13} />
                            Dependents
                          </span>
                          <span className="mono text-fg3">
                            {dependents.length}
                          </span>
                        </div>
                        {relationships(dependents)}
                      </div>
                    </>
                  ) : (
                    <div>
                      {relationships(
                        childNodes
                          .filter((item) => item.id !== selected)
                          .map((item) => item.id),
                      )}
                    </div>
                  )}
                </div>
                <div className="mt-4">
                  <Select
                    label="Relationship scope"
                    value={mode}
                    onChange={setMode}
                    options={[
                      "Relationships",
                      "Dependencies",
                      "Dependents",
                      "Subtree",
                    ]}
                  />
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  className="mt-3 w-full"
                  selected={mode === "Subtree"}
                  aria-pressed={mode === "Subtree"}
                  onClick={() => {
                    if (mode === "Subtree") {
                      setMode("Relationships")
                      act("reset")
                    } else {
                      setMode("Subtree")
                      act("focus")
                    }
                  }}
                >
                  <Focus size={14} />
                  {mode === "Subtree" ? "Unfocus subtree" : "Focus subtree"}
                </Button>
                {mode === "Subtree" && (
                  <p role="status" className="mt-2 text-[11px] text-fg2">
                    Graph focused on the {selected} subtree
                  </p>
                )}
                {debt && (
                  <>
                    <div className="mt-4">
                      <SrcList list={debt.src} />
                    </div>
                    <Button
                      size="sm"
                      className="mt-4 w-full"
                      to={`/app/debt/${debt.id}`}
                    >
                      Investigate {debt.id}
                      <ArrowUpRight size={14} />
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      className="mt-2 w-full"
                      to={`/app/remediation?items=${debt.id}`}
                    >
                      Review AI remediation
                    </Button>
                  </>
                )}
              </>
            ) : (
              <div className="py-8 text-center">
                <Network size={30} className="mx-auto mb-4 text-accent" />
                <h2 className="font-semibold">Follow a relationship</h2>
                <p className="mt-2 text-xs text-fg3">
                  Select a repository, module, or file to inspect its structure
                  and evidence
                </p>
              </div>
            )}
          </Card>
        </div>
      </div>
      <Card className="mt-4 !p-4">
        <ArchitectureLegend />
      </Card>
      {cycles && (
        <Card className="mt-4 !border-med/25 !p-4">
          <div className="flex flex-wrap items-start gap-4">
            <div className="flex items-center gap-3">
              <span className="rounded-xl bg-med/10 p-2.5 text-med">
                <Orbit size={18} />
              </span>
              <div>
                <div className="text-xs font-semibold">
                  Architecture cycle{" "}
                  <span className="mono ml-2 text-med">{text("CY-01")}</span>
                </div>
                <div className="mt-1 text-[10px] text-fg3">
                  3 artifacts · high coupling · 71% co-change
                </div>
              </div>
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                {[...cycleIds, cycleIds[0]].map((id, index) => (
                  <span
                    key={`${id}-${index}`}
                    className="flex items-center gap-2"
                  >
                    <button
                      onClick={() => {
                        select(id)
                        setMode("Relationships")
                      }}
                      className="mono rounded-md border border-med/20 bg-med/5 px-2 py-1 text-[10px] text-med"
                    >
                      {id}
                    </button>
                    {index < 3 && <span className="text-med">→</span>}
                  </span>
                ))}
              </div>
              <p className="mt-2 text-[11px] text-fg2">
                Investigate{" "}
                <span className="mono text-fg">{text(" LedgerReconciler → PaymentController ")}</span>
                : a persistence-to-API dependency inverts the intended layering
              </p>
            </div>
          </div>
        </Card>
      )}
      <div className="mt-4 flex flex-wrap justify-between gap-2 text-[10px] text-fg3">
        <span className="flex items-center gap-1.5">
          <GitBranch size={12} />{repository.snapshot} · {repository.branch} · {repository.last}</span>
        <span>Structural links distinguish containment from dependency</span>
      </div>
    </>
  )
}
