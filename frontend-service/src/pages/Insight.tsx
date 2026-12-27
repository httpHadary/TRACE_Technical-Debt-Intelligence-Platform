import { useRepositoryData } from "../RepositoryData"
import { useMemo, useState } from "react"
import { useNavigate, useParams, Link } from "react-router"
import {
  Sparkles,
  ArrowRight,
  Check,
  GitCompare,
  Play,
  ChevronRight,
  Network,
  Fingerprint,
  X,
} from "lucide-react"
import {
  debts,
  hotspots,
  trend,
  snapshots,
  evidence,
  repositoryFilePath,
  Debt,
  DebtStatus,
} from "../data"
import { LineChart, HotspotMap, ArchGraph, Spark } from "../viz"
import {
  Button,
  Card,
  CardTitle,
  PageHeader,
  Crumb,
  RiskBadge,
  StatusBadge,
  SrcList,
  SrcChip,
  Level,
  Priority,
  SearchBox,
  Select,
  Tabs,
  KindTag,
  Delta,
  Stat,
  Meter,
  Empty,
  useToast,
  cx,
  Info2,
  Kind,
} from "../ui"
import { PrototypeNotice } from "../ui"
import { OutlookPanel } from "../Intelligence"
import { ArchitecturePreview } from "../ArchitectureScene"
import { usePrototype } from "../Prototype"
import { isAnalysisIntegrationAvailable } from "../integration"

/* ------------------------ OVERVIEW ------------------------ */
export function Overview() {
  const { repository, debts, hotspots, snapshots, trend, text } = useRepositoryData()
  const latest = snapshots[snapshots.length - 1], previous = snapshots[snapshots.length - 2]
  const lead = debts[0]

  const nav = useNavigate()
  const { store } = usePrototype()
  const why = [
    "High churn",
    "High bug-fix activity",
    "High complexity",
    "Architecture cycle",
  ]
  return (
    <>
      <PageHeader
        eyebrow={`${store.analysis.target} · ${store.analysis.branch}`}
        title="Repository overview"
        desc="What is wrong, where it is, why it matters, and what to investigate first"
        actions={
          <>
            <Button size="md" variant="secondary" disabled={!isAnalysisIntegrationAvailable} title="Analysis APIs are not integrated yet" to="/app/configure">
              Configure analysis
            </Button>
            <Button size="md" variant="secondary" to="/app/compare">
              <GitCompare size={16} />
              Compare
            </Button>
            <Button size="md" disabled={!isAnalysisIntegrationAvailable} title="Analysis APIs are not integrated yet" to="/app/monitor?run=1">
              <Play size={16} />
              Re-analyze
            </Button>
          </>
        }
      />
      <div className="mono mb-5 flex flex-wrap gap-x-6 gap-y-1 text-xs text-fg3">
        <span>{text("Snapshot #AN-042")}</span>
        <span>{text("Commit f91c20d")}</span>
        <span>{repository.last}</span>
        <span>{latest.src.length} components · {latest.dur}</span>
        <span>{repository.owner} · {store.user} · GitHub connected</span>
      </div>

      <div className="grid gap-4 lg:grid-cols-12">
        <Card level={3} className="lg:col-span-5">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="eyebrow">Current / repository assessment</div>
              <div className="mt-1 text-3xl font-extrabold">
                Elevated, improving
              </div>
            </div>
            <RiskBadge risk="Medium" />
          </div>
          <p className="mt-2 text-fg2">{latest.debt} debt candidates across {repository.files} files. {latest.high} are high risk; the leading candidate is in {lead.module}.</p>
          <div className="mt-5 grid grid-cols-3 gap-4 border-t border-line pt-4">
            <Stat label="Debt items" value={latest.debt} sub={`was ${previous.debt}`} />
            <Stat label="Remediation" value={`${latest.effort}h`} sub={`was ${previous.effort}h`} />
            <Stat label="Cycles" value={latest.cycles} sub={`was ${previous.cycles}`} />
          </div>
        </Card>
        <Card level={2} className="lg:col-span-4">
          <CardTitle
            title={text("Why is PaymentService high risk?")}
            q="Evidence behind the top item"
          />
          <div className="space-y-2">
            {why.map((w, i) => (
              <div key={w} className="flex items-center gap-2 text-sm">
                {i > 0 && <span className="mono text-fg3">+</span>}
                <Check size={14} className="text-ok" />
                {w}
              </div>
            ))}
          </div>
          <Button
            size="sm"
            variant="tertiary"
            className="mt-3 !px-0"
            to={text("/app/debt/TD-101")}
          >
            Inspect assessment
            <ArrowRight size={14} />
          </Button>
        </Card>
        <Card className="lg:col-span-3">
          <CardTitle title="Risk distribution" q="Items by risk level" />
          {[
            ["Critical", repository.name === "payment-service" ? 1 : 0, "var(--crit)"],
            ["High", latest.high - (repository.name === "payment-service" ? 1 : 0), "var(--high)"],
            ["Medium", Math.floor((latest.debt - latest.high) / 2), "var(--med)"],
            ["Low", Math.ceil((latest.debt - latest.high) / 2), "var(--low)"],
          ].map(([l, n, c]) => (
            <div key={l as string} className="mb-2.5">
              <div className="mb-1 flex justify-between text-xs">
                <span>{l}</span>
                <span className="mono">{n}</span>
              </div>
              <Meter v={n as number} max={20} color={c as string} />
            </div>
          ))}
        </Card>

        <Card className="lg:col-span-7">
          <CardTitle
            title="Where should we investigate first?"
            q="Churn × complexity. Bubble size reflects evidence count"
            right={
              <Button variant="tertiary" size="sm" to="/app/hotspots">
                All hotspots
              </Button>
            }
          />
          <HotspotMap
            items={hotspots}
            onPick={(file) => {
              const debt = debts.find((item) => item.file === file)
              nav(
                debt
                  ? `/app/debt/${debt.id}`
                  : `/app/architecture?node=${file.replace(".java", "")}`,
              )
            }}
          />
        </Card>
        <Card className="lg:col-span-5">
          <CardTitle
            title="Did the repository improve?"
            q="Observed debt items · snapshots · lower is better"
          />
          <div className="mb-3 grid grid-cols-2 gap-3">
            <Stat label={`Before · ${previous.id}`} value={previous.debt} sub={previous.date} />
            <Stat label={`After · ${latest.id}`} value={latest.debt} sub={latest.date} />
          </div>
          <LineChart data={trend} keyName="debt" h={230} />
          <div className="mt-3 border-t border-line pt-3">
            <Delta from={previous.debt} to={latest.debt} />
            <p className="mt-2 text-xs text-fg2">
              Aggregate improvement does not prove a specific remediation caused
              it — inspect matched evidence and scope
            </p>
            <Button
              size="sm"
              variant="tertiary"
              className="mt-2 !px-0"
              to="/app/compare"
            >
              Compare before / after
            </Button>
          </div>
        </Card>
        <div className="min-w-0 lg:col-span-8">
          <OutlookPanel compact />
        </div>
        <Card level={3} className="lg:col-span-4">
          <CardTitle
            title="Recommended next action"
            q="Evidence first · human review always"
          />
          <KindTag k="ai" />
          <h3 className="mono mt-4 text-sm font-semibold">{text(" PaymentService.java · P1 ")}</h3>
          <p className="mt-2 text-sm text-fg2">
            Review {lead.file} and its dependency boundary before changing code
            · estimated effort {lead.hours}h, impact {lead.impact}
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button size="sm" to={text("/app/remediation?items=TD-101")}>
              Plan remediation
            </Button>
            <Button size="sm" variant="secondary" to={text("/app/debt/TD-101")}>
              Inspect evidence
            </Button>
          </div>
          <p className="mt-4 text-xs text-fg3">
            {store.proposals[text("TD-101")]
              ? `AI proposal: ${store.proposals[text("TD-101")].state}`
              : "AI assistance is optional — a proposal is not an applied or verified fix"}
          </p>
        </Card>

        <div className="lg:col-span-12">
          <OutlookPanel compact />
        </div>

        <Card className="lg:col-span-7">
          <CardTitle
            title="Top prioritized items"
            right={
              <Button variant="tertiary" size="sm" to="/app/backlog">
                Open backlog
              </Button>
            }
          />
          <ul className="divide-y divide-line">
            {debts.slice(0, 4).map((d) => (
              <li key={d.id}>
                <Link
                  to={`/app/debt/${d.id}`}
                  className="flex items-center gap-3 py-3 hover:bg-surface2/60"
                >
                  <Priority p={d.priority} />
                  <div className="min-w-0 flex-1">
                    <div className="mono truncate text-[13px] font-semibold">
                      {d.file}
                    </div>
                    <div className="truncate text-xs text-fg3">{d.title}</div>
                  </div>
                  <RiskBadge risk={d.risk} />
                  <ChevronRight size={14} className="text-fg3" />
                </Link>
              </li>
            ))}
          </ul>
        </Card>
        <Card className="lg:col-span-5">
          <CardTitle
            title="Evidence distribution"
            q="Signals per source in this snapshot"
          />
          {[
            ["Sonar", repository.findings ?? 0],
            ["Git", debts.reduce((sum, debt) => sum + debt.churn, 0)],
            ["Arch", latest.cycles],
            ["SATD", debts.filter((debt) => debt.src.includes("SATD")).length],
          ].map(([s, n]) => (
            <div key={s as string} className="mb-3">
              <div className="mb-1 flex justify-between">
                <SrcChip s={s as "Sonar"} />
                <span className="mono text-xs">{n}</span>
              </div>
              <Meter v={n as number} max={312} />
            </div>
          ))}
        </Card>

        <Card className="lg:col-span-12">
          <CardTitle
            title="Key insight cards"
            q="Each card lists its evidence source. High values alone do not imply debt"
          />
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-6">
            {[
              ["Risk", "HIGH", "Assessment", "assessment"],
              ["Impact", "HIGH", "Fan-in 9 · co-change", "structural"],
              ["Effort", `${latest.effort}h`, `${latest.debt} candidates`, "assessment"],
              ["Hotspots", String(latest.high), "High-risk candidates", "assessment"],
              ["Arch cycles", "1", "CY-01 · 3 files", "structural"],
              ["Code churn", String(lead.churn), `${lead.file} · changes / 90d`, "historical"],
              ["Bug-fix activity", String(lead.bugfix), "commits · 90d", "historical"],
              ["Co-change", "71%", "Service ↔ Controller", "historical"],
              ["Static findings", String(repository.findings), "SonarQube", "observed"],
              ["SATD", String(debts.filter((debt) => debt.src.includes("SATD")).length), "Focused comment findings", "observed"],
              ["Analysis health", "4 / 4", "components OK", "observed"],
              ["Net debt decrease", String(previous.debt - latest.debt), `${previous.debt} → ${latest.debt} since ${previous.id}`, "assessment"],
            ].map(([l, v, s, k]) => (
              <div
                key={l}
                className="rounded-xl border border-line bg-deep p-3"
              >
                <KindTag k={k as Kind} />
                <div className="mt-2 text-xs text-fg3">{l}</div>
                <div className="mono text-xl font-semibold">{v}</div>
                <div className="text-[11px] text-fg3">{s}</div>
              </div>
            ))}
          </div>
        </Card>
        <Card className="lg:col-span-6">
          <CardTitle title="Recent changes" />
          {[
            ["Debt", `${previous.debt} → ${latest.debt} items`, `Net decrease of ${previous.debt - latest.debt}`],
            ["High risk", `${previous.high} → ${latest.high} items`, `Net decrease of ${previous.high - latest.high}`],
            ["Cycles", `${previous.cycles} → ${latest.cycles}`, "Matched snapshot scope"],
          ].map(([a, b, c]) => (
            <div
              key={a}
              className="flex items-center justify-between border-b border-line py-2.5 last:border-0"
            >
              <span className="mono w-24 text-xs font-semibold text-accent">
                {a}
              </span>
              <span className="flex-1">{b}</span>
              <span className="text-xs text-fg3">{c}</span>
            </div>
          ))}
        </Card>
        <Card className="lg:col-span-6">
          <CardTitle
            title="Architecture hotspots"
            q="The same topology at an overview scale"
            right={
              <Button variant="tertiary" size="sm" to="/app/architecture">
                Open map
              </Button>
            }
          />
          <ArchitecturePreview />
        </Card>
        <Card className="lg:col-span-12">
          <CardTitle
            title="Recommended action / human-controlled remediation"
            q="Evidence supports investigation — AI can propose a change, not verify it by itself"
          />
          <div className="flex flex-wrap items-center gap-4">
            <div className="min-w-0 flex-1">
              <Priority p="P1" />
              <p className="mt-2 text-sm text-fg2">{text(" Review PaymentService's high churn and cycle, plan a behavior-preserving intervention, then compare a post-change snapshot ")}</p>
            </div>
            <Button size="sm" to={text("/app/remediation?items=TD-101")}>
              Plan remediation
            </Button>
            <Button
              size="sm"
              variant="secondary"
              to={text("/app/remediation?items=TD-101")}
            >
              <Sparkles size={14} />
              Review AI assistance
            </Button>
          </div>
        </Card>
      </div>
    </>
  )
}

/* ------------------------ HOTSPOTS ------------------------ */
export function Hotspots() {
  const { debts, hotspots, text } = useRepositoryData()

  const [view, setView] = useState("Table")
  const [lvl, setLvl] = useState("Files")
  const [q, setQ] = useState("")
  const [risk, setRisk] = useState("All")
  const nav = useNavigate()
  const rows = debts.filter(
    (d) =>
      (d.file + d.module).toLowerCase().includes(q.toLowerCase()) &&
      (risk === "All" || d.risk === risk),
  )
  const grouped =
    lvl === "Files"
      ? rows
      : Object.values(
          rows.reduce<Record<string, Debt>>((a, d) => {
            const k = lvl === "Modules" ? d.module : d.module.split("/")[0]
            a[k] = a[k]
              ? {
                  ...a[k],
                  file: k,
                  ev: a[k].ev + d.ev,
                  churn: a[k].churn + d.churn,
                  bugfix: a[k].bugfix + d.bugfix,
                  smells: a[k].smells + d.smells,
                  cx: Math.max(a[k].cx, d.cx),
                }
              : { ...d, file: k }
            return a
          }, {}),
        )
  return (
    <>
      <PageHeader
        eyebrow="Exploration"
        title="Hotspots"
        desc="Artifacts where several evidence dimensions overlap. A hotspot is a lead for assessment, not a verdict"
        actions={
          <Tabs
            items={["Table", "Map"]}
            value={view}
            onChange={(value) => {
              setView(value)
              if (value === "Map") setLvl("Files")
            }}
          />
        }
      />
      <div className="mb-4 flex flex-wrap items-end gap-2">
        <Tabs
          items={["Files", "Modules", "Components"]}
          value={lvl}
          onChange={(value) => {
            setLvl(value)
            if (value !== "Files") setView("Table")
          }}
        />
        <SearchBox value={q} onChange={setQ} placeholder="Search hotspots" />
        <Select
          label="Risk"
          value={risk}
          onChange={setRisk}
          options={["All", "High", "Medium", "Low"]}
        />
      </div>
      {view === "Map" ? (
        <Card>
          {rows.length ? (
            <HotspotMap
              items={hotspots.filter((item) =>
                rows.some((row) => row.file === item.f),
              )}
              onPick={(file) =>
                nav(`/app/debt/${debts.find((debt) => debt.file === file)!.id}`)
              }
            />
          ) : (
            <Empty
              icon={<Fingerprint size={24} />}
              title="No hotspots match"
              desc="Clear the search or risk filter to inspect the repository map"
            />
          )}
        </Card>
      ) : grouped.length === 0 ? (
        <Empty
          icon={<Fingerprint size={24} />}
          title="No hotspots found"
          desc="Nothing matches these filters. Adjust the risk level or clear the search"
        />
      ) : (
        <div className="s1 overflow-x-auto">
          <table className="tbl min-w-[1100px]">
            <thead>
              <tr>
                <th>Artifact</th>
                <th>Risk</th>
                <th>Impact</th>
                <th>Effort</th>
                <th>Priority</th>
                <th>Sources</th>
                <th>Churn</th>
                <th>Bug-fix</th>
                <th>Cx</th>
                <th>Smells</th>
                <th>Arch</th>
              </tr>
            </thead>
            <tbody>
              {grouped.map((d) => (
                <tr
                  tabIndex={0}
                  onKeyDown={(event) => {
                    if (
                      event.target === event.currentTarget &&
                      event.key === "Enter"
                    )
                      event.currentTarget.click()
                  }}
                  key={d.file}
                  onClick={() => nav(`/app/debt/${d.id}`)}
                >
                  <td>
                    <div className="mono text-[13px] font-semibold">
                      {d.file}
                    </div>
                    <div className="mono text-[11px] text-fg3">{d.module}</div>
                  </td>
                  <td>
                    <RiskBadge risk={d.risk} />
                  </td>
                  <td>
                    <Level v={d.impact} />
                  </td>
                  <td>
                    <Level v={d.effort} />
                  </td>
                  <td>
                    <Priority p={d.priority} />
                  </td>
                  <td>
                    <SrcList list={d.src} />
                  </td>
                  <td className="mono">{d.churn}</td>
                  <td className="mono">{d.bugfix}</td>
                  <td className="mono">{d.cx}</td>
                  <td className="mono">{d.smells}</td>
                  <td>
                    {d.cycle ? (
                      <span className="mono text-xs text-crit">
                        ⟳ {d.cycle}
                      </span>
                    ) : (
                      <span className="text-fg3">—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

/* ------------------------ BACKLOG ------------------------ */
export function Backlog() {
  const { debts, text } = useRepositoryData()

  const { store, plan } = usePrototype()
  const nav = useNavigate()
  const toast = useToast()
  const [q, setQ] = useState("")
  const [status, setStatus] = useState("All")
  const [risk, setRisk] = useState("All")
  const [sort, setSort] = useState("Priority")
  const [sel, setSel] = useState<string[]>([])
  const st = Object.fromEntries(
    Object.entries(store.plans).map(([id, state]) => [
      id,
      state === "Verified"
        ? "Resolved"
        : state === "In progress" || state === "Ready for verification"
          ? "In Progress"
          : state === "Planned"
            ? "Planned"
            : "Detected",
    ]),
  ) as Record<string, DebtStatus>
  const rows = useMemo(() => {
    let l = debts.filter(
      (d) =>
        (d.file + d.title).toLowerCase().includes(q.toLowerCase()) &&
        (status === "All" || (st[d.id] ?? d.status) === status) &&
        (risk === "All" || d.risk === risk),
    )
    if (sort === "Effort (low first)")
      l = [...l].sort((a, b) => a.hours - b.hours)
    if (sort === "Evidence") l = [...l].sort((a, b) => b.ev - a.ev)
    return l
  }, [q, status, risk, sort, st])
  const toggle = (id: string) =>
    setSel((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]))
  return (
    <>
      <PageHeader
        eyebrow="Prioritized"
        title="Debt backlog"
        desc="Focused candidates ranked by risk and impact against effort. Open any row to see why it ranks where it does"
      />

      <div className="mb-4 flex flex-wrap items-end gap-2">
        <SearchBox value={q} onChange={setQ} placeholder="Search debt items" />
        <Select
          label="Status"
          value={status}
          onChange={setStatus}
          options={["All", "Detected", "Planned", "In Progress", "Resolved"]}
        />
        <Select
          label="Risk"
          value={risk}
          onChange={setRisk}
          options={["All", "High", "Medium", "Low"]}
        />
        <Select
          label="Sort"
          value={sort}
          onChange={setSort}
          options={["Priority", "Effort (low first)", "Evidence"]}
        />
      </div>
      {sel.length > 0 && (
        <div className="s3 fade-up mb-4 flex flex-wrap items-center justify-between gap-3 px-4 py-3">
          <span className="text-sm font-semibold">{sel.length} selected</span>
          <div className="flex gap-2">
            <Button
              size="sm"
              onClick={() => nav(`/app/remediation?items=${sel.join(",")}`)}
            >
              Plan remediation
            </Button>
            <Button size="sm" variant="tertiary" onClick={() => setSel([])}>
              <X size={14} />
              Clear
            </Button>
          </div>
        </div>
      )}
      <div className="s1 overflow-x-auto">
        <table className="tbl min-w-[1100px]">
          <thead>
            <tr>
              <th className="w-10"></th>
              <th>Priority</th>
              <th>Debt item</th>
              <th>Risk</th>
              <th>Impact</th>
              <th>Effort</th>
              <th>Evidence</th>
              <th>Status</th>
              <th>Detected</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((d) => (
              <tr
                tabIndex={0}
                onKeyDown={(event) => {
                  if (
                    event.target === event.currentTarget &&
                    event.key === "Enter"
                  )
                    event.currentTarget.click()
                }}
                key={d.id}
                onClick={() => nav(`/app/debt/${d.id}`)}
              >
                <td onClick={(e) => e.stopPropagation()}>
                  <input
                    type="checkbox"
                    aria-label={`Select ${d.id}`}
                    checked={sel.includes(d.id)}
                    onChange={() => toggle(d.id)}
                    className="h-4 w-4 accent-[#906cc3]"
                  />
                </td>
                <td>
                  <Priority p={d.priority} />
                </td>
                <td className="w-[320px] min-w-[240px] max-w-[320px]">
                  <Link
                    to={`/app/debt/${d.id}`}
                    title={d.title}
                    className="line-clamp-2 break-words font-semibold leading-snug"
                  >
                    {d.title}
                  </Link>
                  <div
                    title={d.file}
                    className="mono mt-0.5 truncate text-[11px] text-fg3"
                  >
                    {d.id} · {d.file}
                  </div>
                </td>
                <td className="whitespace-nowrap">
                  <RiskBadge risk={d.risk} />
                </td>
                <td>
                  <Level v={d.impact} />
                </td>
                <td>
                  <div className="space-y-0.5">
                    <Level v={d.effort} />
                    <div className="mono text-[11px] text-fg3">~{d.hours}h</div>
                  </div>
                </td>
                <td>
                  <SrcList list={d.src} />
                  <div className="mono mt-1 text-[11px] text-fg3">
                    {d.ev} signals
                  </div>
                </td>
                <td onClick={(e) => e.stopPropagation()}>
                  {d.status === "Resolved" ||
                  store.plans[d.id] === "Verified" ? (
                    <>
                      <StatusBadge s="Resolved" />
                      {store.plans[d.id] === "Verified" && (
                        <span className="mt-1 block text-[10px] text-fg3">
                          Verification recorded
                        </span>
                      )}
                    </>
                  ) : (
                    <select
                      aria-label={`Planning status of ${d.id}`}
                      className="input !h-9 !w-auto !text-xs"
                      value={st[d.id] ?? d.status}
                      onChange={(e) => {
                        plan(
                          [d.id],
                          e.target.value === "In Progress"
                            ? "In progress"
                            : e.target.value === "Planned"
                              ? "Planned"
                              : "Not started",
                        )
                        toast(
                          `${d.id} planning status updated — verification still requires re-analysis`,
                        )
                      }}
                    >
                      {["Detected", "Planned", "In Progress"].map((o) => (
                        <option key={o}>{o}</option>
                      ))}
                    </select>
                  )}
                </td>
                <td className="text-xs text-fg3">{d.detected}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {rows.length === 0 && (
          <div className="p-6">
            <Empty
              icon={<Check size={24} />}
              title="No debt items match"
              desc="Clear filters, or re-analyze to refresh the backlog"
            />
          </div>
        )}
      </div>
    </>
  )
}

/* ------------------------ DEBT DETAIL ------------------------ */
export function DebtDetail() {
  const { debts, snapshots, text } = useRepositoryData()

  const { id } = useParams()
  const d = debts.find((x) => x.id === id)
  const { store } = usePrototype()
  const toast = useToast()
  const nav = useNavigate()
  const [ai, setAi] = useState(false)
  if (!d)
    return (
      <Empty
        icon={<Fingerprint size={24} />}
        title="Debt item not found"
        desc="This debt item is not present in the selected snapshot."
        cta={
          <Button size="sm" to="/app/backlog">
            Open backlog
          </Button>
        }
      />
    )
  const rows: [Kind, string, string, string][] = [
    ["observed", "SonarQube", `Cognitive complexity = ${d.cx}`, d.risk],
    ["historical", "Git History", `Churn ${d.churn} changes`, d.risk],
    ["historical", "Git History", `Bug-fix commits ${d.bugfix}`, d.risk],
    ...(d.cycle
      ? [
          [
            "structural",
            "Architecture",
            `Cycle ${d.cycle} detected`,
            "Medium",
          ] as [Kind, string, string, string],
        ]
      : []),
  ]
  return (
    <>
      <PageHeader
        crumbs={
          <>
            <Crumb to="/app/backlog">Backlog</Crumb>
            <Crumb>{d.id}</Crumb>
          </>
        }
        eyebrow={`${d.module}/${d.file}`}
        title={d.title}
        actions={
          <>
            <Button
              size="md"
              variant="secondary"
              to={`/app/remediation?items=${d.id}`}
            >
              Plan remediation
            </Button>
            <Button size="md" to={`/app/remediation?items=${d.id}`}>
              Review verification
            </Button>
          </>
        }
      />
      <Card level={2} className="mb-4">
        <div className="grid grid-cols-2 gap-5 md:grid-cols-5">
          <div>
            <div className="eyebrow">Risk</div>
            <div className="mt-1.5">
              <RiskBadge risk={d.risk} />
            </div>
          </div>
          <div>
            <div className="eyebrow">Impact</div>
            <div className="mt-1.5">
              <Level v={d.impact} />
            </div>
          </div>
          <div>
            <div className="eyebrow">Effort</div>
            <div className="mt-1.5">
              <Level v={d.effort} />{" "}
              <span className="mono text-xs text-fg3">~{d.hours}h</span>
            </div>
          </div>
          <div>
            <div className="eyebrow">Priority</div>
            <div className="mt-1.5">
              <Priority p={d.priority} />
            </div>
          </div>
          <div>
            <div className="eyebrow">Status</div>
            <div className="mt-1.5">
              {store.plans[d.id] ? (
                <span className="text-xs">{store.plans[d.id]}</span>
              ) : (
                <StatusBadge s={d.status} />
              )}
            </div>
          </div>
        </div>
      </Card>
      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <div className="space-y-4">
          <Card>
            <CardTitle
              title="Why this is technical debt"
              q="Evidence + context + assessment → debt candidate"
            />
            <p className="text-fg2">
              {d.file} has {d.churn} recorded changes, {d.bugfix} bug-fix
              commits and complexity {d.cx}
              {d.cycle
                ? `, with a detected dependency cycle ${d.cycle}`
                : ", without a detected dependency cycle"}{" "}
              — the combined evidence supports a {d.risk.toLowerCase()} risk
              assessment, not certainty about future defects
            </p>
            <div className="mt-4 flex items-center gap-2 overflow-x-auto text-xs font-semibold">
              {[
                "Evidence",
                "Context",
                "Assessment",
                "Debt candidate",
                "Risk / Impact / Effort",
                "Priority " + d.priority,
              ].map((s, i, a) => (
                <span key={s} className="flex items-center gap-2">
                  <span
                    className={cx(
                      "whitespace-nowrap rounded-lg border px-2.5 py-1.5",
                      i === a.length - 1
                        ? "border-[#bfa8df] bg-[#511b9d] text-white"
                        : "border-line bg-deep text-fg2",
                    )}
                  >
                    {s}
                  </span>
                  {i < a.length - 1 && (
                    <ChevronRight size={12} className="text-fg3" />
                  )}
                </span>
              ))}
            </div>
          </Card>
          <Card>
            <CardTitle
              title="Evidence"
              q="Priority → Assessment → Evidence → Source"
              right={
                <Button variant="tertiary" size="sm" to="/app/evidence">
                  Evidence explorer
                </Button>
              }
            />
            <ul className="divide-y divide-line">
              {rows.map(([k, s, m, c]) => (
                <li key={m} className="flex flex-wrap items-center gap-3 py-3">
                  <div className="w-28">
                    <KindTag k={k} />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="mono text-[13px]">{m}</div>
                    <div className="text-xs text-fg3">{s}</div>
                  </div>
                  <Level v={c as "High"} />
                </li>
              ))}
            </ul>
          </Card>
          <div className="grid gap-4 md:grid-cols-3">
            {[
              [
                "Risk explanation",
                `${d.bugfix} bug-fix commits in ${d.churn} changes, complexity ${d.cx} and ${d.smells} smells contribute to the ${d.risk} assessment`,
              ],
              [
                "Impact explanation",
                `${d.impact} estimated impact — inspect dependents and architecture context before changing the file`,
              ],
              [
                "Effort estimation",
                `About ${d.hours}h, ${d.effort} — includes review, implementation and testing, not a delivery commitment`,
              ],
            ].map(([t, b]) => (
              <Card key={t}>
                <h4 className="mb-1 text-sm font-bold">{t}</h4>
                <p className="text-[13px] text-fg2">{b}</p>
              </Card>
            ))}
          </div>
          <Card>
            <CardTitle
              title="Repository context across snapshots"
              q="Tracked complexity index — these are not historical measurements of the selected file"
            />
            <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
              {snapshots.map((s) => (
                <Link
                  to={`/app/history/${s.id}`}
                  key={s.id}
                  className="rounded-xl border border-line bg-deep p-3 text-center"
                >
                  <div className="mono text-[11px] text-fg3">#{s.id}</div>
                  <div className="mono mt-1 text-lg font-semibold">{s.cx}</div>
                  <div className="text-[10px] text-fg3">tracked complexity</div>
                </Link>
              ))}
            </div>
          </Card>
        </div>
        <div className="space-y-4">
          <Card level={3}>
            <div className="mb-3 flex items-center gap-2 text-sm font-bold">
              <Sparkles size={15} className="text-[#e8a6ff]" />
              AI-assisted interpretation
            </div>
            <p className="mb-3 text-xs text-fg3">
              Generated from the evidence at left. It explains; it does not
              measure
            </p>
            {!ai ? (
              <div className="flex flex-col gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => setAi(true)}
                >
                  Explain this assessment
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  to={`/app/remediation?items=${d.id}`}
                >
                  Generate remediation recommendation
                </Button>
              </div>
            ) : (
              <div className="fade-up rounded-xl border border-dashed border-[#e8a6ff]/50 bg-[#e8a6ff]/5 p-3 text-[13px] text-fg2">
                <KindTag k="ai" />
                <p className="mt-2">
                  {d.file}'s change activity, defect history and complexity
                  support investigation of concentrated responsibilities
                  {d.cycle ? " and cycle-forming dependencies" : ""} — a
                  behavior-preserving refactor may help, but requires tests and
                  re-analysis
                </p>
                <div className="mt-2 text-[11px] text-fg3">
                  Based on this item's {d.src.join(", ")} evidence
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  className="mt-3"
                  to={`/app/remediation?items=${d.id}`}
                >
                  Review a proposed change
                </Button>
              </div>
            )}
          </Card>
          <Card>
            <CardTitle title="Architecture context" />
            {d.cycle ? (
              <>
                <ArchitecturePreview selected={d.file.replace(".java", "")} />
                <p className="mt-2 text-xs text-fg3">
                  Member of cycle {d.cycle}
                </p>
              </>
            ) : (
              <p className="text-fg2">No dependency cycle involves this file</p>
            )}
            <Button
              size="sm"
              variant="tertiary"
              className="mt-3"
              to={`/app/architecture?node=${d.file.replace(".java", "")}`}
            >
              Open topology
            </Button>
          </Card>
          <Card>
            <CardTitle title="Related" />
            <div className="space-y-2 text-sm">
              {debts
                .filter((x) => x.id !== d.id)
                .slice(0, 3)
                .map((x) => (
                  <Link
                    key={x.id}
                    to={`/app/debt/${x.id}`}
                    className="mono flex items-center justify-between rounded-lg px-2 py-1.5 text-xs hover:bg-surface2"
                  >
                    {x.file}
                    <RiskBadge risk={x.risk} />
                  </Link>
                ))}
            </div>
          </Card>
          <Card>
            <CardTitle title="Verification state" />
            <p className="text-fg2">
              {store.plans[d.id] === "Verified"
                ? "Verified against post-change evidence"
                : d.status === "Resolved"
                  ? "Resolved in the archived record — this is not a new intervention"
                  : "Not yet verified — approve and apply a change, then re-analyze before recording improvement"}
            </p>
            <Button
              size="sm"
              className="mt-3"
              to={`/app/remediation?items=${d.id}`}
            >
              Open verification
            </Button>
          </Card>
        </div>
      </div>
    </>
  )
}

/* ------------------------ EVIDENCE ------------------------ */
export function Evidence() {
  const { repository, debts, evidence, repositoryFilePath, text } = useRepositoryData()

  const [src, setSrc] = useState("All")
  const [sel, setSel] = useState(0)
  const rows = evidence.filter((e) => src === "All" || e.src === src)
  const e = rows[sel] ?? rows[0]
  return (
    <>
      <PageHeader
        eyebrow={`Traceability / ${e?.artifact ?? repository.name} / ${repository.snapshot}`}
        title="Evidence explorer"
        desc="Every priority traces to an assessment, its evidence and the original source"
        actions={
          <Select
            label="Source"
            value={src}
            onChange={(v) => {
              setSrc(v)
              setSel(0)
            }}
            options={["All", "Sonar", "Git", "Arch", "SATD"]}
          />
        }
      />
      <Card className="mb-4">
        <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
          {[
            [
              "Priority",
              debts.find((debt) => debt.file === e?.artifact)?.priority ?? "—",
            ],
            [
              "Assessment",
              `Risk ${debts.find((debt) => debt.file === e?.artifact)?.risk ?? "—"}`,
            ],
            ["Evidence", e?.metric ?? "No matching evidence"],
            ["Source", e ? e.src : "—"],
          ].map(([a, b], i) => (
            <span key={a} className="flex items-center gap-2">
              <span className="rounded-lg border border-line bg-deep px-3 py-1.5">
                <span className="eyebrow mr-2">{a}</span>
                {b}
              </span>
              {i < 3 && <ChevronRight size={14} className="text-fg3" />}
            </span>
          ))}
        </div>
      </Card>
      <div className="space-y-4">
        <div className="s1 overflow-x-auto">
          <table className="tbl min-w-[720px]">
            <thead>
              <tr>
                <th>Source</th>
                <th>Metric</th>
                <th>Value</th>
                <th>Artifact</th>
                <th>Contribution</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr
                  tabIndex={0}
                  onKeyDown={(event) => {
                    if (
                      event.target === event.currentTarget &&
                      event.key === "Enter"
                    )
                      event.currentTarget.click()
                  }}
                  key={i}
                  onClick={() => setSel(i)}
                  className={i === sel ? "bg-surface2" : ""}
                >
                  <td>
                    <SrcChip s={r.src} />
                  </td>
                  <td>{r.metric}</td>
                  <td className="mono text-xs">{r.value}</td>
                  <td className="mono text-xs text-fg2">{r.artifact}</td>
                  <td>
                    <Level v={r.contrib as "High"} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!e && (
          <Empty
            icon={<Fingerprint size={24} />}
            title="No evidence in this artifact scope"
            desc={text("No SATD records are available for PaymentService in this snapshot.")}
            cta={
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  setSrc("All")
                  setSel(0)
                }}
              >
                Clear source filter
              </Button>
            }
          />
        )}
        {e && (
          <Card level={2}>
            <div className="mb-3 flex items-center justify-between">
              <KindTag k={e.kind as Kind} />
              <SrcChip s={e.src} />
            </div>
            <h3 className="text-lg font-bold">{e.metric}</h3>
            <div className="mono my-3 text-2xl font-semibold">{e.value}</div>
            <dl className="space-y-2 text-sm">
              {[
                ["Artifact", e.artifact],
                ["File path", repositoryFilePath(e.artifact)],
                [
                  "Debt candidate",
                  debts.find((debt) => debt.file === e.artifact)?.id ?? "—",
                ],
                ["Snapshot", text("AN-042")],
                ["Context", e.ctx],
                ["Contribution to assessment", e.contrib],
              ].map(([a, b]) => (
                <div
                  key={a}
                  className="flex justify-between gap-4 border-t border-line pt-2"
                >
                  <dt className="text-fg3">{a}</dt>
                  <dd className="mono text-right text-xs">{b}</dd>
                </div>
              ))}
            </dl>
            <Info2>
              This value is collected from the repository. It is not generated
              by AI
            </Info2>
          </Card>
        )}
      </div>
    </>
  )
}
export { Network, Spark }
