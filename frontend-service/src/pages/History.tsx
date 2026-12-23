import { useRepositoryData } from "../RepositoryData"
import { useMemo, useState } from "react"
import { Link, useNavigate, useParams, useSearchParams } from "react-router"
import {
  Sparkles,
  GitCompare,
  ArrowRight,
  Check,
  RotateCcw,
  ThumbsUp,
  ThumbsDown,
} from "lucide-react"
import { snapshots, trend, aiRecords, activity, debts } from "../data"
import { LineChart } from "../viz"
import { RemediationWorkspace } from "../Intelligence"
import { PrototypeNotice } from "../ui"
import { usePrototype, type Proposal } from "../Prototype"
import { OutlookPanel } from "../Intelligence"
import {
  Button,
  Card,
  CardTitle,
  PageHeader,
  Crumb,
  RiskBadge,
  AnBadge,
  SrcList,
  SrcChip,
  Delta,
  Tabs,
  SearchBox,
  Select,
  Stat,
  KindTag,
  Priority,
  StatusBadge,
  cx,
  Info2,
  Pill,
  Empty,
  useToast,
} from "../ui"

/* ------------------------ EVOLUTION ------------------------ */
export function Evolution() {
  const { snapshots, trend, text } = useRepositoryData()

  const [k, setK] = useState("Debt items")
  const map: Record<string, [string, string, string]> = {
    "Debt items": ["debt", "var(--accent-strong)", ""],
    "High-risk": ["high", "var(--high)", ""],
    Complexity: ["cx", "var(--low)", ""],
    Smells: ["smells", "var(--med)", ""],
    Cycles: ["cycles", "var(--crit)", ""],
    "Effort (h)": ["effort", "var(--ok)", "h"],
  }
  const [key, col, unit] = map[k]
  return (
    <>
      <PageHeader
        eyebrow="History"
        title="Evolution"
        desc="How debt changed across analysis snapshots"
        actions={
          <Button size="md" to="/app/compare">
            <GitCompare size={16} />
            Compare snapshots
          </Button>
        }
      />
      <Card className="mb-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <CardTitle
            title="Trend across snapshots"
            q="Hover a point for its value"
          />
          <Tabs items={Object.keys(map)} value={k} onChange={setK} />
        </div>
        <LineChart data={trend} keyName={key} color={col} unit={unit} h={260} />
      </Card>
      <div className="mb-4">
        <OutlookPanel />
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        {[
          ["Net debt decrease", String(trend[trend.length - 2].debt - trend[trend.length - 1].debt), `${trend[trend.length - 2].debt} → ${trend[trend.length - 1].debt}`, "var(--ok)"],
          ["High-risk decrease", String(trend[trend.length - 2].high - trend[trend.length - 1].high), `${trend[trend.length - 2].high} → ${trend[trend.length - 1].high}`, "var(--ok)"],
          ["Cycle decrease", String(trend[trend.length - 2].cycles - trend[trend.length - 1].cycles), `${trend[trend.length - 2].cycles} → ${trend[trend.length - 1].cycles}`, "var(--ok)"],
        ].map(([a, n, d, c]) => (
          <Card key={a} level={2}>
            <div className="eyebrow" style={{ color: c }}>
              {a}
            </div>
            <div className="mono mt-1 text-4xl font-semibold">{n}</div>
            <p className="text-fg3">{d}</p>
          </Card>
        ))}
      </div>
      <Card className="mt-4">
        <CardTitle title="Snapshot timeline" />
        <div className="flex items-center overflow-x-auto pb-2">
          {snapshots.map((s, i) => (
            <div key={s.id} className="flex flex-1 items-center">
              <Link
                to={`/app/history/${s.id}`}
                className="min-w-[110px] rounded-xl border border-line bg-deep p-3 text-center hover:border-linestrong"
              >
                <div className="mono text-xs text-accent">#{s.id}</div>
                <div className="text-[11px] text-fg3">{s.date}</div>
                <div className="mono mt-1 text-lg font-semibold">{s.debt}</div>
              </Link>
              {i < snapshots.length - 1 && (
                <div className="h-px min-w-6 flex-1 bg-linestrong" />
              )}
            </div>
          ))}
        </div>
      </Card>
    </>
  )
}

/* ------------------------ COMPARE ------------------------ */
export function Compare() {
  const { snapshots, text } = useRepositoryData()

  const [a, setA] = useState(text("AN-041"))
  const [b, setB] = useState(text("AN-042"))
  const A = snapshots.find((s) => s.id === a)!,
    B = snapshots.find((s) => s.id === b)!
  const rows: [string, number, number, string, string, string?][] = [
    ["Technical debt items", A.debt, B.debt, "down", ""],
    ["High-risk items", A.high, B.high, "down", ""],
    ["Architecture cycles", A.cycles, B.cycles, "down", ""],
    ["Mean tracked complexity", A.cx, B.cx, "down", ""],
    ["Tracked code smells", A.smells, B.smells, "down", ""],
    ["Estimated effort", A.effort, B.effort, "down", "h"],
  ]
  return (
    <>
      <PageHeader eyebrow="Historical comparison" title="Snapshot comparison" />

      {a === b && (
        <Info2>
          The same snapshot is selected on both sides — choose different
          snapshots to compare changes
        </Info2>
      )}
      <Card level={3} className="mb-4 p-6">
        <div className="grid items-center gap-4 md:grid-cols-[1fr_auto_1fr]">
          {[
            [A, "Before · baseline snapshot", a, setA],
            [B, "After · comparison snapshot", b, setB],
          ].map(([s, l, v, set], i) => (
            <div
              key={i}
              className={cx(
                "rounded-2xl border border-line bg-surface/60 p-4",
                i === 1 && "md:order-3",
              )}
            >
              <div className="eyebrow mb-1">{l as string}</div>
              <select
                aria-label={l as string}
                className="input mono !w-auto"
                value={v as string}
                onChange={(e) => {
                  const change = set as (value: string) => void
                  change(e.target.value)
                }}
              >
                {snapshots.map((x) => (
                  <option key={x.id}>{x.id}</option>
                ))}
              </select>
              <div className="mono mt-3 text-xs text-fg2">
                commit: {(s as typeof A).commit}
                <br />
                date: {(s as typeof A).date}
              </div>
            </div>
          ))}
          <div className="mono text-center text-xs text-accent md:order-2">
            vs
            <br />⟷
          </div>
        </div>
      </Card>
      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <Card>
          <CardTitle
            title="Metric changes"
            q="Observed and derived metrics. Direction is labeled in text, not only color"
          />
          <ul className="divide-y divide-line">
            {rows.map(([l, f, t, g, u]) => (
              <li
                key={l}
                className="flex flex-wrap items-center justify-between gap-2 py-3"
              >
                <span className="text-fg2">{l}</span>
                <Delta from={f} to={t} unit={u} good={g as "down"} />
              </li>
            ))}
            <li className="flex flex-wrap items-center justify-between gap-2 py-3">
              <span className="text-fg2">Overall risk</span>
              <span className="flex items-center gap-2">
                <RiskBadge risk={A.risk} />
                <ArrowRight size={14} className="text-fg3" />
                <RiskBadge risk={B.risk} />
              </span>
            </li>
          </ul>
        </Card>
        <div className="space-y-4">
          <Card>
            <CardTitle title="Debt movement" />
            <p className="text-sm text-fg2">Net debt change: {B.debt - A.debt > 0 ? "+" : ""}{B.debt - A.debt} items · {A.debt} → {B.debt}</p>
            <Info2>Net change is not the number resolved; inspect matched artifact evidence to attribute improvement.</Info2>
          </Card>
          <Card>
            <CardTitle title="Before / change / after / verification" />
            <p className="text-[13px] text-fg2">
              Before: {A.id} · After: {B.id} · debt {A.debt} → {B.debt} · cycles{" "}
              {A.cycles} → {B.cycles}
            </p>
            <p className="mt-3 text-xs text-fg2">
              Change: intervention metadata and matched file-level evidence are
              required to attribute improvement — they are not supplied for
              every archived record pair
            </p>
            <Info2>
              Verification is separate from metric comparison — use the
              remediation workflow to inspect the remediation lifecycle
            </Info2>
            <Button
              size="sm"
              variant="secondary"
              className="mt-3"
              to={text("/app/remediation?items=TD-101")}
            >
              Review intervention workflow
            </Button>
          </Card>
        </div>
      </div>
    </>
  )
}

/* ------------------------ REMEDIATION ------------------------ */
export function Remediation() {
  return <RemediationWorkspace />
}

/* ------------------------ ANALYSIS HISTORY ------------------------ */
// One lifecycle wording for every history view
const applied = [
  "Applied",
  "Re-analysis",
  "Verification",
  "Re-analysis failed",
  "Verified",
  "Not improved",
]
function lifecycleSummary(proposal: Proposal) {
  if (proposal.state === "Generation failed")
    return "AI generation failed · no proposal produced"
  const decision =
    proposal.state === "Rejected"
      ? "rejected"
      : proposal.state === "Changes requested"
        ? "changes requested"
        : ["Suggested", "Reviewed"].includes(proposal.state)
          ? "awaiting decision"
          : "approved"
  const apply = applied.includes(proposal.state)
    ? "applied to remediation branch"
    : proposal.state === "Apply failed"
      ? "apply failed"
      : "not applied"
  const analysis =
    proposal.state === "Re-analysis failed"
      ? "re-analysis failed"
      : proposal.verification
        ? `re-analyzed (${proposal.verification.runId})`
        : proposal.state === "Re-analysis"
          ? "re-analysis run, not yet verified"
          : "not re-analyzed"
  const result = proposal.verification
    ? `verification: ${proposal.verification.outcome.toLowerCase()}`
    : "not verified"
  return `Revision ${proposal.revision} · from ${proposal.snapshot} · decision: ${decision} · ${apply} · ${analysis} · ${result}`
}

function SnapshotHistory() {
  const { repository, snapshots, text } = useRepositoryData()

  const { store } = usePrototype()
  const nav = useNavigate()
  const [sel, setSel] = useState(text("AN-042"))
  const [q, setQ] = useState("")
  const [st, setSt] = useState("All")
  const [src, setSrc] = useState("All")
  const [sort, setSort] = useState("Newest")
  const list = useMemo(() => {
    let l = [...snapshots].filter(
      (s) =>
        (s.id + s.commit).toLowerCase().includes(q.toLowerCase()) &&
        (st === "All" || s.status === st) &&
        (src === "All" || s.src.includes(src as "Sonar")),
    )
    l.sort((a, b) =>
      sort === "Newest"
        ? b.id.localeCompare(a.id)
        : sort === "Oldest"
          ? a.id.localeCompare(b.id)
          : sort === "Debt count"
            ? b.debt - a.debt
            : 0,
    )
    return l
  }, [q, st, src, sort])
  const cur = snapshots.find((s) => s.id === sel) ?? snapshots[3]
  return (
    <>
      <div className="mb-6" />
      <Card className="mb-4">
        <div className="eyebrow mb-3">Timeline</div>
        <div className="relative flex items-start justify-between overflow-x-auto px-4 pb-1 pt-2">
          <div className="absolute left-8 right-8 top-[19px] h-px bg-linestrong" />
          {snapshots.map((s) => (
            <button
              key={s.id}
              onClick={() => setSel(s.id)}
              aria-pressed={sel === s.id}
              className="relative z-10 flex min-w-[90px] flex-col items-center gap-1 transition-transform hover:-translate-y-0.5"
            >
              <span
                className={cx(
                  "h-5 w-5 rounded-full border-2 transition-all",
                  sel === s.id
                    ? "scale-125 border-[#bfa8df] bg-[#906cc3] shadow-[0_0_14px_#906cc3]"
                    : "border-linestrong bg-bg",
                )}
              />
              <span className="mono text-[11px] font-semibold">#{s.id}</span>
              <span className="text-[10px] text-fg3">{s.date}</span>
            </button>
          ))}
        </div>
        <div
          key={cur.id}
          className="fade-up mt-4 grid gap-4 rounded-2xl border border-line bg-deep p-4 md:grid-cols-5"
        >
          <Stat
            label="Commit"
            value={<span className="mono text-base">{cur.commit}</span>}
            sub={`${cur.date} · ${cur.dur}`}
          />
          <Stat label="Debt" value={cur.debt} />
          <Stat label="High risk" value={cur.high} />
          <Stat label="Cycles" value={cur.cycles} />
          <Stat label="Effort" value={`${cur.effort}h`} />
          <div className="md:col-span-5 flex flex-wrap items-center justify-between gap-2">
            <SrcList list={cur.src} />
            <Button size="sm" to={`/app/history/${cur.id}`}>
              Open snapshot
              <ArrowRight size={14} />
            </Button>
          </div>
        </div>
      </Card>
      {store.runs.some((run) => run.id.startsWith("RUN-")) && (
        <Card className="mb-4">
          <CardTitle
            title="Recent analysis runs"
            q={text("Configuration and outcome · source snapshot AN-042")}
          />
          {store.runs
            .filter((run) => run.id.startsWith("RUN-"))
            .map((run) => (
              <CardTitle
                key={run.id}
                title={`${run.id} · ${run.status}`}
                q={`${run.branch} · ${run.scope} · ${run.when}`}
                right={
                  <Button size="sm" variant="secondary" to="/app/monitor">
                    View analysis
                  </Button>
                }
              />
            ))}
        </Card>
      )}
      <div className="mb-4 flex flex-wrap items-end gap-2">
        <SearchBox
          value={q}
          onChange={setQ}
          placeholder="Search ID or commit"
        />
        <Select
          label="Status"
          value={st}
          onChange={setSt}
          options={["All", "Completed", "Partially Completed", "Failed"]}
        />
        <Select
          label="Source"
          value={src}
          onChange={setSrc}
          options={["All", "Sonar", "Git", "Arch", "SATD"]}
        />
        <Select
          label="Sort"
          value={sort}
          onChange={setSort}
          options={["Newest", "Oldest", "Debt count"]}
        />
      </div>
      {list.length === 0 ? (
        <Empty
          icon={<RotateCcw size={22} />}
          title="No snapshots match"
          desc="Change the filters or run a new analysis"
        />
      ) : (
        <div className="s1 overflow-x-auto">
          <table className="tbl min-w-[1000px]">
            <thead>
              <tr>
                <th>Analysis</th>
                <th>Branch · commit</th>
                <th>Date</th>
                <th>Sources</th>
                <th>Status</th>
                <th>Debt</th>
                <th>High</th>
                <th>Cycles</th>
                <th>Effort</th>
                <th>Duration</th>
                <th>Marks</th>
              </tr>
            </thead>
            <tbody>
              {list.map((s, i) => (
                <tr
                  tabIndex={0}
                  onKeyDown={(event) => {
                    if (
                      event.target === event.currentTarget &&
                      event.key === "Enter"
                    )
                      event.currentTarget.click()
                  }}
                  key={s.id}
                  onClick={() => nav(`/app/history/${s.id}`)}
                >
                  <td className="mono font-semibold text-accent">#{s.id}</td>
                  <td className="mono text-xs">{repository.branch} · {s.commit}</td>
                  <td className="text-xs">{s.date}, 2026</td>
                  <td>
                    <SrcList list={s.src} />
                  </td>
                  <td>
                    <AnBadge s={s.status} />
                  </td>
                  <td className="mono">{s.debt}</td>
                  <td className="mono">{s.high}</td>
                  <td className="mono">{s.cycles}</td>
                  <td className="mono">{s.effort}h</td>
                  <td className="mono text-xs text-fg3">{s.dur}</td>
                  <td className="text-[11px] text-fg3">Archived record</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

export function SnapshotDetail() {
  const { repository, snapshots, debts, text } = useRepositoryData()

  const { id } = useParams()
  const s = snapshots.find((x) => x.id === id)
  const previous = snapshots[snapshots.findIndex((item) => item.id === id) - 1]
  if (!s)
    return (
      <Empty
        icon={<RotateCcw size={24} />}
        title="Snapshot not found"
        desc="This identifier is not in the archived record history"
        cta={
          <Button size="sm" to="/app/history">
            Open analysis history
          </Button>
        }
      />
    )
  const baseline = snapshots[snapshots.findIndex(snapshot => snapshot.id === s.id) - 1]
  return (
    <>
      <PageHeader
        crumbs={
          <>
            <Crumb to="/app/repositories">{text("payment-service")}</Crumb>
            <Crumb to="/app/history">Analysis history</Crumb>
            <Crumb>{s.id}</Crumb>
          </>
        }
        eyebrow="Analysis snapshot"
        title={`Snapshot #${s.id}`}
        actions={
          <Button size="md" to="/app/compare">
            <GitCompare size={16} />
            Compare with another snapshot
          </Button>
        }
      />
      <div className="mono mb-4 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-fg2">
        <span>{text("payment-service")}</span>
        <span>main</span>
        <span>{s.commit}</span>
        <span>{s.date}, 2026</span>
        <AnBadge s={s.status} />
      </div>
      <div className="mb-4 flex flex-wrap items-end gap-2">
        <Button size="sm" variant="secondary" to="/app/hotspots">
          View findings
        </Button>
        <Button size="sm" variant="secondary" to="/app/backlog">
          View debt backlog
        </Button>
        <Button size="sm" variant="secondary" to="/app/architecture">
          View architecture
        </Button>
        <Button size="sm" variant="secondary" to="/app/evidence">
          View evidence
        </Button>
        <Button size="sm" variant="secondary" to="/app/history?view=ai">
          <Sparkles size={14} />
          View AI analysis
        </Button>
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <Card level={3} className="lg:col-span-2">
          <div className="eyebrow mb-2">Executive technical summary</div>
          <p className="text-base text-fg2">
            {s.debt} debt items, {s.high} high-risk, {s.cycles} architecture{" "}
            {s.cycles === 1 ? "cycle" : "cycles"}. Estimated remediation effort{" "}
            {s.effort}h. Overall risk <RiskBadge risk={s.risk} />
          </p>
          <div className="mt-5 grid grid-cols-2 gap-4 md:grid-cols-5">
            <Stat label="Debt" value={s.debt} />
            <Stat label="High risk" value={s.high} />
            <Stat label="Cycles" value={s.cycles} />
            <Stat label="Complexity" value={s.cx} />
            <Stat label="Effort" value={`${s.effort}h`} />
          </div>
        </Card>
        <Card>
          <CardTitle title="Evidence summary" />
          <SrcList list={s.src} />
          <p className="mono mt-3 text-xs text-fg3">
            {repository.findings} static findings · {s.src.length} components
          </p>
        </Card>
        <Card>
          <CardTitle title="Changed" />
          <ul className="space-y-2 text-sm">
            {[
              [
                "Comparison baseline",
                previous?.id ?? "First snapshot",
              ],
              [
                "Net debt change",
                previous ? String(s.debt - previous.debt) : "—",
              ],
              [
                "Net high-risk change",
                previous ? String(s.high - previous.high) : "—",
              ],
              [
                "Net cycle change",
                previous ? String(s.cycles - previous.cycles) : "—",
              ],
              ["AI state", "Suggested only"],
              ["Verification", "Not attributed"],
            ].map(([a, b]) => (
              <li key={a} className="flex justify-between">
                <span className="text-fg2">{a}</span>
                <span className="mono">{b}</span>
              </li>
            ))}
          </ul>
        </Card>
        <Card className="lg:col-span-2">
          <CardTitle title="Current prioritized debt items" q="Current backlog leads · historical snapshot metrics are shown above" />
          <ul className="divide-y divide-line">
            {debts.slice(0, 3).map((d) => (
              <li key={d.id}>
                <Link
                  to={`/app/debt/${d.id}`}
                  className="flex items-center gap-3 py-3"
                >
                  <Priority p={d.priority} />
                  <span className="mono flex-1 truncate text-[13px]">
                    {d.file}
                  </span>
                  <RiskBadge risk={d.risk} />
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  )
}

/* ------------------------ AI ------------------------ */
export function AiHistory() {
  const { aiRecords, debts, text } = useRepositoryData()

  const { store } = usePrototype()
  const [q, setQ] = useState("")
  const list = aiRecords
    .map((record) => ({
      ...record,
      status:
        record.status === "Failed"
          ? "Failed"
          : record.fb !== "—"
            ? "Reviewed"
            : "Suggested",
    }))
    .filter((record) =>
      (record.intent + record.artifact).toLowerCase().includes(q.toLowerCase()),
    )
  return (
    <>
      <PageHeader
        eyebrow="Optional · AI-assisted"
        title="AI analysis history"
        desc="Explanations generated from existing evidence. The deterministic assessment remains the source of truth"
        actions={
          <SearchBox
            value={q}
            onChange={setQ}
            placeholder="Search AI analyses"
          />
        }
      />

      {store.proposalHistory.length > 0 && (
        <Card className="mb-4">
          <CardTitle
            title="Earlier generated revisions"
            q="Regeneration preserves the preceding review result — it does not erase a rejected recommendation"
          />
          <ul className="divide-y divide-line">
            {store.proposalHistory
              .filter((proposal) =>
                (proposal.id + proposal.debtId)
                  .toLowerCase()
                  .includes(q.toLowerCase()),
              )
              .map((proposal) => (
                <li
                  key={`${proposal.id}-${proposal.revision}`}
                  className="py-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="mono text-xs">
                      {proposal.id} · revision {proposal.revision} ·{" "}
                      {proposal.snapshot}
                    </span>
                    <span className="text-xs text-fg2">{proposal.state}</span>
                  </div>
                  <p className="mt-2 text-[10px] text-fg3">
                    Generated: {proposal.when} · diff proposed: yes ·
                    application:{" "}
                    {["Applied", "Verified"].includes(proposal.state)
                      ? "applied"
                      : "not applied"}{" "}
                    · verification:{" "}
                    {proposal.state === "Verified"
                      ? "verified"
                      : "not verified"}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {proposal.events?.map((event, index) => (
                      <span
                        key={index}
                        className="rounded-md border border-line px-2 py-1 text-[10px] text-fg2"
                        title={event.when}
                      >
                        {event.state}
                      </span>
                    ))}
                  </div>
                </li>
              ))}
          </ul>
        </Card>
      )}
      <div className="mb-4 grid gap-4 md:grid-cols-2">
        {Object.values(store.proposals)
          .filter((proposal) =>
            (
              proposal.id +
              debts.find((debt) => debt.id === proposal.debtId)?.file
            )
              .toLowerCase()
              .includes(q.toLowerCase()),
          )
          .map((proposal) => (
            <Card key={proposal.id} level={2}>
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <KindTag k="ai" />
                <span className="rounded-lg border border-line px-2 py-1 text-xs">
                  {proposal.state}
                </span>
              </div>
              <h3 className="font-semibold">
                Proposed remediation ·{" "}
                {debts.find((debt) => debt.id === proposal.debtId)?.file}
              </h3>
              <p className="mono mt-2 text-xs text-fg3">
                {proposal.id} · {proposal.snapshot} · revision{" "}
                {proposal.revision}
              </p>
              <p className="mt-2 text-xs text-fg2">
                {proposal.when} · measured evidence supports the recommendation,
                not a guarantee of improvement
              </p>
              <p className="mt-2 text-xs text-fg2">
                {lifecycleSummary(proposal)}
              </p>
              <Button
                size="sm"
                className="mt-4"
                variant="secondary"
                to={`/app/remediation?items=${proposal.debtId}`}
              >
                Review proposal and evidence
              </Button>
            </Card>
          ))}
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        {list.map((a) => (
          <Card
            key={a.id}
            className="transition-transform hover:-translate-y-0.5"
          >
            <div className="mb-2 flex items-center justify-between text-xs">
              <span className="flex items-center gap-1.5 text-[#e8a6ff]">
                <Sparkles size={12} />
                {a.type}
              </span>
              <span className="mono text-fg3">{a.id}</span>
            </div>
            <h3 className="font-bold">{a.intent}</h3>
            <div className="mono mt-1 text-xs text-fg2">{a.artifact}</div>
            <div className="mt-3">
              <div className="eyebrow mb-1.5">Based on</div>
              <SrcList list={a.src} />
            </div>
            <div className="mono mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-fg3">
              <span>{a.when}</span>
              <span>#{a.snap}</span>
              {a.status === "Failed" ? (
                <Pill color="var(--crit)" bg="transparent">
                  Failed
                </Pill>
              ) : (
                <span>feedback: {a.fb}</span>
              )}
            </div>
            <p className="mt-3 text-xs text-fg2">
              {a.status === "Failed"
                ? "Generation failed — no suggestion produced"
                : "Suggested · archived record · no code applied · not verified"}
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" to={`/app/ai/${a.id}`}>
                Open
              </Button>
              <Button size="sm" variant="tertiary" to="/app/compare">
                Compare
              </Button>
              <Button size="sm" variant="tertiary" to="/app/evidence">
                View evidence
              </Button>
            </div>
          </Card>
        ))}
      </div>
    </>
  )
}

export function AiDetail() {
  const { repository, snapshots, aiRecords, debts, text } = useRepositoryData()

  const { id } = useParams()
  const record = aiRecords.find((entry) => entry.id === id)
  const [feedback, setFeedback] = useState<string | null>(null)
  if (!record)
    return (
      <Empty
        icon={<Sparkles size={24} />}
        title="AI insight not found"
        desc="No archived record insight matches this identifier"
        cta={
          <Button size="sm" to="/app/history?view=ai">
            Open AI history
          </Button>
        }
      />
    )
  if (record.id !== text("AI-118"))
    return (
      <>
        <PageHeader
          eyebrow="AI insight / archived record"
          title={record.intent}
        />
        <Card>
          <KindTag k="ai" />
          <div className="mono my-3 text-xs text-fg2">
            {record.id} · {record.snap} · {record.when} · {record.artifact}
          </div>
          <SrcList list={record.src} />
          <p className="my-4 text-sm text-fg2">
            {record.status === "Failed"
              ? "Generation failed — no recommendation, diff, application or verification is available for this record"
              : record.type === "Remediation recommendation"
                ? "Suggested strategy: investigate the cycle-forming dependency, introduce a stable interface boundary, preserve behavior with tests, then compare evidence after human-reviewed remediation"
                : "This archived insight interprets the listed evidence sources — detailed historical file measurements and a generated code diff are not supplied for this record"}
          </p>
          <p className="mb-4 text-xs text-fg3">
            Review state: Suggested · no code applied · not verified
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              variant="secondary"
              to={`/app/history/${record.snap}`}
            >
              Inspect source snapshot
            </Button>
            <Button size="sm" to={text("/app/remediation?items=TD-101")}>
              Review current remediation workflow
            </Button>
          </div>
        </Card>
      </>
    )
  return (
    <>
      <PageHeader
        crumbs={
          <>
            <Crumb to="/app/history?view=ai">AI history</Crumb>
            <Crumb>{text("AI-118")}</Crumb>
          </>
        }
        eyebrow="AI-assisted analysis"
        title={text("Why is PaymentService.java considered high priority?")}
      />
      <div className="grid gap-4 lg:grid-cols-[1.5fr_1fr]">
        <div className="space-y-4">
          <Card level={3} className="p-6">
            <KindTag k="ai" />
            <p className="mt-3 text-base leading-relaxed text-fg">{text(" PaymentService.java ranks P1 because four independent signals coincide. It changes more than most files")}{" "}
              <b className="text-accent">[2]</b>, a notable share of those
              changes are bug fixes <b className="text-accent">[3]</b>, its
              complexity is far above the module norm{" "}
              <b className="text-accent">[1]</b>, and it sits in a dependency
              cycle <b className="text-accent">[4]</b>. Together they suggest
              that changes here are costly and risky
            </p>
            <Info2>
              Archived explanation based on the displayed evidence; it does not
              introduce new measurements
            </Info2>
            <div className="mt-4 flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="secondary"
                selected={feedback === "Helpful"}
                onClick={() => setFeedback("Helpful")}
              >
                <ThumbsUp size={15} />
                Helpful
              </Button>
              <Button
                size="sm"
                variant="secondary"
                selected={feedback === "Not helpful"}
                onClick={() => setFeedback("Not helpful")}
              >
                <ThumbsDown size={15} />
                Not helpful
              </Button>
            </div>
            {feedback && (
              <p role="status" className="mt-2 text-xs text-fg3">
                Feedback recorded locally: {feedback}
              </p>
            )}
          </Card>
          <Card>
            <CardTitle
              title="Evidence references"
              q="Measured evidence. Not AI-generated"
            />
            <ol className="space-y-2">
              {[
                ["Sonar", `High complexity · ${debts[0].cx}`, "observed"],
                ["Git", `High churn · ${debts[0].churn} changes`, "historical"],
                ["Git", `Bug-fix activity · ${debts[0].bugfix} commits`, "historical"],
                ["Arch", "Architecture cycle · CY-01", "structural"],
              ].map(([s, t, k], i) => (
                <li
                  key={i}
                  className="flex items-center gap-3 rounded-xl border border-line bg-deep p-3"
                >
                  <span className="mono flex h-6 w-6 items-center justify-center rounded-md bg-surface3 text-xs">
                    {i + 1}
                  </span>
                  <span className="flex-1 text-sm">{t}</span>
                  <SrcChip s={s as "Sonar"} />
                </li>
              ))}
            </ol>
          </Card>
        </div>
        <div className="space-y-4">
          <Card>
            <CardTitle title="Context" />
            <dl className="mono space-y-2 text-xs">
              {[
                ["Repository", text("payment-service")],
                ["Snapshot", `${record.snap} · ${snapshots.find((snapshot) => snapshot.id === record.snap)?.date ?? "Archived"}`],
                ["Artifact", text("PaymentService.java")],
              ].map(([a, b]) => (
                <div key={a} className="flex justify-between gap-3">
                  <dt className="text-fg3">{a}</dt>
                  <dd>{b}</dd>
                </div>
              ))}
            </dl>
            <div className="mt-3">
              <SrcList list={["Sonar", "Git", "Arch"]} />
            </div>
          </Card>
          <Card level={2}>
            <CardTitle
              title="Assessment context"
              q="Deterministic, evidence-based"
            />
            <div className="grid grid-cols-2 gap-4">
              <Stat label="Risk" value="High" />
              <Stat label="Impact" value="High" />
              <Stat label="Effort" value="Medium" />
              <Stat label="Priority" value="P1" />
            </div>
          </Card>
          <Card>
            <div className="grid grid-cols-2 gap-4 text-xs">
              <div>
                <div className="eyebrow mb-2">Actual analysis</div>
                {[
                  "SonarQube findings",
                  "Git churn",
                  "Bug-fix history",
                  "Dependency cycle",
                  "Risk assessment",
                  "Effort estimation",
                ].map((x) => (
                  <div key={x} className="flex items-center gap-1.5 py-0.5">
                    <Check size={12} className="text-ok" />
                    {x}
                  </div>
                ))}
              </div>
              <div>
                <div className="eyebrow mb-2" style={{ color: "#e8a6ff" }}>
                  AI assistance
                </div>
                {["Explanation", "Summary", "Remediation recommendation"].map(
                  (x) => (
                    <div
                      key={x}
                      className="flex items-center gap-1.5 py-0.5 text-[#e8a6ff]"
                    >
                      <Sparkles size={11} />
                      {x}
                    </div>
                  ),
                )}
              </div>
            </div>
          </Card>
        </div>
      </div>
    </>
  )
}

export function Activity() {
  const { activity, text } = useRepositoryData()

  const { store } = usePrototype()
  return (
    <>
      <PageHeader
        eyebrow="Engineering log"
        title="Analysis activity"
        desc="Analyses, comparisons, verification, AI generation and remediation actions in one stream"
      />

      {Object.values(store.proposals).length > 0 && (
        <Card className="mb-4">
          <CardTitle title="AI review and remediation activity" />
          <ul className="divide-y divide-line">
            {Object.values(store.proposals).map((proposal) => (
              <li
                key={proposal.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3"
              >
                <div>
                  <div className="mono text-xs">
                    {proposal.debtId} · {proposal.snapshot}
                  </div>
                  <p className="mt-1 text-xs text-fg3">
                    {lifecycleSummary(proposal)}
                  </p>
                  <ol className="mt-1.5 flex flex-wrap gap-x-3 gap-y-1">
                    {(proposal.events ?? []).map((event, index) => (
                      <li key={index} className="text-[10px] text-fg2">
                        {event.state}{" "}
                        <span className="mono text-fg3">{event.when}</span>
                      </li>
                    ))}
                  </ol>
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  to={`/app/remediation?items=${proposal.debtId}`}
                >
                  Inspect intervention
                </Button>
              </li>
            ))}
          </ul>
        </Card>
      )}
      <div className="s1 divide-y divide-line">
        {activity.map((a, i) => (
          <div key={i} className="flex flex-wrap items-center gap-4 px-5 py-4">
            <span
              className="mono w-28 text-[11px] font-semibold tracking-widest"
              style={{ color: a.c }}
            >
              [{a.t}]
            </span>
            <div className="min-w-0 flex-1">
              <div className="font-semibold">{a.m}</div>
              <div className="text-xs text-fg3">{a.d}</div>
            </div>
            <span className="mono text-xs text-fg3">{a.w}</span>
          </div>
        ))}
      </div>
    </>
  )
}

const historyViews = {
  Snapshots: "snapshots",
  "AI Analysis": "ai",
  Activity: "activity",
} as const
type HistoryView = keyof typeof historyViews
export function History() {
  const [params, setParams] = useSearchParams()
  const view =
    (Object.keys(historyViews) as HistoryView[]).find(
      (key) => historyViews[key] === params.get("view"),
    ) ?? "Snapshots"
  return (
    <>
      <PageHeader
        eyebrow="Evidence archive"
        title="Analysis history"
        desc="Every analysis is an immutable record of repository evidence and assessment"
        actions={
          <Tabs
            items={Object.keys(historyViews) as HistoryView[]}
            value={view}
            onChange={(next) =>
              setParams(
                next === "Snapshots" ? {} : { view: historyViews[next] },
                { replace: true },
              )
            }
          />
        }
      />
      {view === "Snapshots" ? (
        <SnapshotHistory />
      ) : view === "AI Analysis" ? (
        <AiHistory />
      ) : (
        <Activity />
      )}
    </>
  )
}
