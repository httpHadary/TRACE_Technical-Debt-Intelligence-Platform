import AnalysisProgress from "../AnalysisProgress"
import { getRepositoryData, repositoryCatalog } from "../catalog"
import { useEffect, useMemo, useState } from "react"
import { Link, useNavigate, useParams, useSearchParams } from "react-router"
import {
  GitBranch,
  Play,
  RefreshCw,
  Settings2,
  Trash2,
  Plus,
  Check,
  Pause,
  FolderGit2,
  ArrowRight,
  Lock,
  MinusCircle,
  Eye,
} from "lucide-react"
import { repos, pipeline, AnStatus } from "../data"
import {
  Github,
  Button,
  Card,
  CardTitle,
  PageHeader,
  Crumb,
  RiskBadge,
  AnBadge,
  SearchBox,
  Select,
  Empty,
  Meter,
  SrcChip,
  useToast,
  cx,
  Stat,
  Info2,
  ErrorState,
  Skeleton,
} from "../ui"
import { Dialog, PrototypeNotice } from "../ui"
import { usePrototype } from "../Prototype"
import { hasServiceConnection, requestService } from "../integration"
import { Overview } from "./Insight"

export function Repositories() {
  const { store, refreshRepositories, selectRepository } = usePrototype()
  const repos = store.repositories
  const [q, setQ] = useState("")
  const [st, setSt] = useState("All")
  const [sort, setSort] = useState("Last analysis")
  const [first, setFirst] = useState(false)
  const [connect, setConnect] = useState(false)
  const [choice, setChoice] = useState("payment-service")
  const { update } = usePrototype()
  const nav = useNavigate()
  const list = useMemo(() => {
    let l = repos.filter(
      (r) =>
        !store.removed.includes(r.name) &&
        r.name.includes(q.toLowerCase()) &&
        (st === "All" || r.status === st),
    )
    if (sort === "Last analysis")
      l = [...l].sort(
        (first, second) =>
          Number(second.last.match(/May (\d+)/)?.[1] ?? 0) -
          Number(first.last.match(/May (\d+)/)?.[1] ?? 0),
      )
    if (sort === "Debt count") l = [...l].sort((a, b) => b.debt - a.debt)
    if (sort === "Name") l = [...l].sort((a, b) => a.name.localeCompare(b.name))
    if (sort === "Last analysis")
      l = [...l].sort(
        (a, b) =>
          (Date.parse(b.last.split(" · ")[0]) || 0) -
          (Date.parse(a.last.split(" · ")[0]) || 0),
      )
    return l
  }, [q, st, sort, store.removed, repos])
  return (
    <>
      <PageHeader
        eyebrow="Workspace"
        title="Repositories"
        desc="Repository records and their latest available analysis"
        actions={
          <>
            <Button
              size="md"
              onClick={() =>
                document
                  .querySelector<HTMLInputElement>(
                    'input[placeholder="Search repositories"]',
                  )
                  ?.focus()
              }
            >
              <Plus size={16} />
              Select repository
            </Button>
          </>
        }
      />
      {store.repositoryError && (
        <ErrorState
          title="Repositories could not be accessed"
          desc={store.repositoryError}
          actions={
            <Button size="sm" onClick={refreshRepositories}>
              Retry
            </Button>
          }
        />
      )}

      {first ? (
        <Empty
          icon={<FolderGit2 size={26} />}
          title="Connect your first repository"
          desc="Pick a GitHub repository and branch to explore repository history, SonarQube findings, and architecture evidence in a TRACE snapshot"
          cta={
            <div className="mt-2 flex flex-wrap justify-center gap-3">
              <Button
                size="lg"
                to={store.authenticated ? "/app/configure" : "/login"}
              >
                <Github size={20} />
                Connect from GitHub
              </Button>
              <Button size="lg" variant="secondary" to="/cli">
                Use the CLI
              </Button>
            </div>
          }
        />
      ) : (
        <>
          <div className="mb-4 flex flex-wrap items-end gap-2">
            <SearchBox
              value={q}
              onChange={setQ}
              placeholder="Search repositories"
            />
            <Select
              label="Filter by analysis state"
              value={st}
              onChange={setSt}
              options={[
                "All",
                "Completed",
                "Running",
                "Partially Completed",
                "Failed",
                "Queued",
              ]}
            />
            <Select
              label="Sort"
              value={sort}
              onChange={setSort}
              options={["Last analysis", "Debt count", "Name"]}
            />
          </div>
          {list.length === 0 ? (
            <Empty
              icon={<FolderGit2 size={24} />}
              title="No repositories match"
              desc="Clear the search or change the state filter"
              cta={
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    setQ("")
                    setSt("All")
                  }}
                >
                  Clear filters
                </Button>
              }
            />
          ) : (
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {list.map((r, i) => (
                <Card
                  key={r.name}
                  level={i === 0 ? 2 : 1}
                  className="group relative cursor-pointer transition-transform hover:-translate-y-0.5"
                >
                  <Link
                    to={`/app/repositories/${r.name}`}
                    onClick={() => selectRepository(r.name)}
                    aria-label={`Open ${r.name}`}
                    className="block after:absolute after:inset-0 after:rounded-[inherit] after:content-['']"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <span className="mono block truncate text-[15px] font-semibold group-hover:text-accent">
                          {r.name}
                        </span>
                        <div className="text-xs text-fg3">
                          {r.owner} · {r.lang}
                        </div>
                      </div>
                      <div className="flex shrink-0 items-center gap-2">
                        <AnBadge s={r.status} />
                      </div>
                    </div>
                    <div className="mono mt-4 flex items-center gap-3 text-xs text-fg2">
                      <span className="flex items-center gap-1">
                        <GitBranch size={12} />
                        {r.branch}
                      </span>
                      <span className="text-fg3">{r.snapshot}</span>
                    </div>
                    <div className="mt-4 grid grid-cols-3 gap-3 border-t border-line pt-4">
                      <Stat label="Debt" value={r.debt || "—"} />
                      <Stat label="High risk" value={r.high || "—"} />
                      <div>
                        <div className="eyebrow">Risk</div>
                        <div className="mt-1.5">
                          {r.debt ? (
                            <RiskBadge risk={r.risk} />
                          ) : (
                            <span className="text-fg3">—</span>
                          )}
                        </div>
                      </div>
                    </div>
                    <div className="mt-4 text-xs text-fg3">
                      Last analysis · {r.last}
                    </div>
                    {r.findings && (
                      <div className="mt-2 text-xs text-fg3">
                        {r.findings} findings · {r.commits?.toLocaleString()}{" "}
                        commits · {r.files} files
                      </div>
                    )}
                  </Link>
                  <div className="relative z-10 mt-4 flex flex-wrap items-center gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      to={`/app/configure?repository=${r.name}`}
                    >
                      Configure analysis
                    </Button>
                    <Button size="sm" variant="secondary" to={`/app/monitor?repository=${r.name}&run=1`}>
                      <RefreshCw size={14} />{r.status === "Queued" ? "Analyze" : "Re-analyze"}
                    </Button>
                    <Button
                      size="sm"
                      variant="tertiary"
                      to={`/app/repositories/${r.name}`}
                    >
                      Repository overview
                      <ArrowRight size={14} />
                    </Button>
                    <Link
                      to={`/app/repositories/${r.name}`}
                      className="iconbtn ml-auto"
                      aria-label={`Open ${r.name} repository overview`}
                      title="Repository overview"
                    >
                      <Eye size={16} />
                    </Link>
                  </div>
                </Card>
              ))}
            </div>
          )}
        </>
      )}
    </>
  )
}

export function RepoDetail() {
  const { name } = useParams()
  const { store, update } = usePrototype()
  const repos = store.repositories
  const navigate = useNavigate()
  const [remove, setRemove] = useState(false)
  const r = repos.find((repository) => repository.name === name)
  if (!r || store.removed.includes(r.name))
    return (
      <Empty
        icon={<FolderGit2 size={24} />}
        title="Repository unavailable"
        desc="This repository is not available in your workspace."
        cta={
          <Button size="sm" to="/app/repositories">
            Back to repositories
          </Button>
        }
      />
    )
  if (repositoryCatalog[r.name]) return <Overview />
  return (
    <>
      <PageHeader
        crumbs={
          <>
            <Crumb to="/app/repositories">Repositories</Crumb>
            <Crumb>{r.name}</Crumb>
          </>
        }
        eyebrow={r.owner}
        title={r.name}
        actions={
          <>
            <Button
              size="md"
              variant="secondary"
              to={`/app/configure?repository=${r.name}`}
            >
              <Settings2 size={16} />
              Configure analysis
            </Button>
            <Button size="md" to={`/app/monitor?repository=${r.name}&run=1`}>
              <RefreshCw size={16} />
              Re-analyze
            </Button>
          </>
        }
      />
      <div className="grid gap-4 lg:grid-cols-3">
        <Card level={2} className="lg:col-span-2">
          <CardTitle title="Repository identity" />
          <div className="grid grid-cols-2 gap-5 md:grid-cols-4">
            <Stat
              label="Owner"
              value={
                <span className="mono break-all text-base">{r.owner}</span>
              }
            />
            <Stat
              label="Branch"
              value={<span className="mono text-base">{r.branch}</span>}
            />
            <Stat
              label="Snapshot"
              value={<span className="mono text-base">{r.snapshot}</span>}
            />
            <Stat
              label="Commit"
              value={
                <span className="mono text-base">
                  {r.name === "payment-service" ? "f91c20d" : "Not supplied"}
                </span>
              }
            />
          </div>
          <div className="mt-6 flex items-center gap-3 border-t border-line pt-4">
            <AnBadge s={r.status} />
            <span className="text-xs text-fg3">Last analysis · {r.last}</span>
          </div>
        </Card>
        <Card>
          <CardTitle
            title={
              r.name === "payment-service"
                ? "Latest snapshot components"
                : "Expected evidence components"
            }
          />
          <div className="space-y-2">
            {(["Sonar", "Git", "Arch", "SATD"] as const).map((s) => (
              <div key={s} className="flex items-center justify-between">
                <SrcChip
                  s={s}
                  off={s === "SATD" && r.name !== "payment-service"}
                />
                {r.name === "payment-service" ? (
                  <Check size={14} className="text-ok" />
                ) : (
                  <span className="text-[10px] text-fg3">
                    {s === "SATD" ? "Optional" : "Required"}
                  </span>
                )}
              </div>
            ))}
          </div>
          <div className="mt-4 text-xs text-fg3">
            Historical period · last 12 months
          </div>
        </Card>
        <Card className="lg:col-span-3">
          <CardTitle
            title="Engineering intelligence"
            q="Current health → evidence → historical trend → outlook → prioritized intervention"
          />
          <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
            <Stat
              label="Debt items"
              value={r.status === "Queued" ? "Not analyzed" : r.debt}
            />
            <Stat
              label="High-risk items"
              value={r.status === "Queued" ? "—" : r.high}
            />
            <Stat
              label="Risk"
              value={
                r.status === "Queued" ? (
                  <span className="text-xs text-fg3">Not assessed</span>
                ) : (
                  <RiskBadge risk={r.risk} />
                )
              }
            />
            <Stat
              label="Estimated effort"
              value={r.name === "payment-service" ? "61h" : "Not supplied"}
            />
          </div>
          <div className="mt-5 flex flex-wrap gap-2">
            {[
              ["Browse files", "files"],
              ["Overview", "overview"],
              ["Issues & hotspots", "hotspots"],
              ["Architecture", "architecture"],
              ["Historical trends", "evolution"],
              ["Future outlook", "outlook"],
              ["AI remediation", "remediation"],
              ["Analysis history", "history"],
            ].map(([label, route]) => (
              <Button
                key={route}
                size="sm"
                variant="secondary"
                to={`/app/${route}`}
              >
                {label}
              </Button>
            ))}
          </div>
        </Card>
        <Card className="lg:col-span-3">
          <CardTitle
            title="Remove from workspace"
            q="Removing this local repository record does not delete code from GitHub"
            right={
              <Button
                variant="danger"
                size="sm"
                onClick={() => setRemove(true)}
              >
                <Trash2 size={14} />
                Remove repository
              </Button>
            }
          />
        </Card>
      </div>
      {remove && (
        <Dialog
          title={`Remove ${r.name} from this workspace?`}
          onClose={() => setRemove(false)}
        >
          <p className="mb-4 text-sm text-fg2">
            This repository record will be hidden for this session. No GitHub
            code is deleted.
          </p>
          <div className="flex gap-2">
            <Button
              size="sm"
              variant="danger"
              onClick={() => {
                update({ removed: [...store.removed, r.name] })
                navigate("/app/repositories")
              }}
            >
              Remove record
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setRemove(false)}
            >
              Cancel
            </Button>
          </div>
        </Dialog>
      )}
    </>
  )
}

export function Configure() {
  const { store, update } = usePrototype()
  const repos = store.repositories
  const [params] = useSearchParams()
  const [target, setTarget] = useState(
    params.get("repository") ?? store.analysis.target,
  )
  const dataset = getRepositoryData(target)
  const modules = [...new Set(dataset.debts.map((debt) => debt.module))]
  const [branch, setBranch] = useState(store.analysis.branch)
  const [selectedModules, setSelectedModules] = useState<string[]>(
    store.analysis.scope === "Entire repository"
      ? [getRepositoryData(store.analysis.target).debts[0].module]
      : store.analysis.scope.split(", "),
  )
  const [on, setOn] = useState(() => {
    let satd = store.analysis.satd
    try {
      const value = sessionStorage.getItem("td360-pref-Include SATD by default")
      if (value !== null) satd = value === "true"
    } catch {}
    return { Sonar: true, Git: true, Arch: true, SATD: satd }
  })
  const [period, setPeriod] = useState(store.analysis.period)
  const [scope, setScope] = useState(
    store.analysis.scope !== "Entire repository"
      ? "Selected modules"
      : "Entire repository",
  )
  const nav = useNavigate()
  const steps = [
    "Repository",
    ...(["Git", "Sonar", "Arch", "SATD"] as const)
      .filter((k) => on[k])
      .map(
        (k) =>
          ({
            Git: "Git History",
            Sonar: "SonarQube",
            Arch: "Architecture",
            SATD: "SATD",
          })[k],
      ),
    "Evidence Aggregation",
    "Assessment",
    "Risk · Impact · Effort",
    "Prioritization",
    "Snapshot",
  ]
  return (
    <>
      <PageHeader
        crumbs={
          <>
            <Crumb to="/app/repositories">Repositories</Crumb>
            <Crumb to={`/app/repositories/${target}`}>{target}</Crumb>
            <Crumb>Configure</Crumb>
          </>
        }
        title="Configure analysis"
        desc="Choose which repository signals to include in this TRACE assessment. Git history, SonarQube, and architecture are required; SATD is optional"
        actions={
          <Button
            size="md"
            disabled={scope === "Selected modules" && !selectedModules.length}
            onClick={() => {
              update({
                analysis: {
                  satd: on.SATD,
                  branch,
                  period,
                  scope:
                    scope === "Selected modules"
                      ? selectedModules.join(", ")
                      : scope,
                  target,
                },
              })
              nav(`/app/repositories/${target}`)
            }}
          >
            <Check size={16} />
            Save configuration
          </Button>
        }
      />
      <div className="grid gap-4 lg:grid-cols-[1.2fr_1fr]">
        <div className="space-y-4">
          <Card>
            <CardTitle title="Target" />
            <div className="grid gap-4 md:grid-cols-2">
              <Select
                label="Target"
                value={target}
                onChange={(name) => {
                  setTarget(name)
                  setBranch(getRepositoryData(name).repository.branch)
                  setScope("Entire repository")
                  setSelectedModules([getRepositoryData(name).debts[0].module])
                }}
                options={repos
                  .filter(
                    (repository) => !store.removed.includes(repository.name),
                  )
                  .map((repository) => repository.name)}
              />
              <label className="control-label">
                Branch
                <select
                  className="input mono"
                  value={branch}
                  onChange={(event) => setBranch(event.target.value)}
                >
                  <option>{dataset.repository.branch}</option>
                  {hasServiceConnection && <option>develop</option>}
                  {hasServiceConnection && <option>release/2.4</option>}
                </select>
              </label>
              <label className="control-label">
                Historical period
                <select
                  className="input"
                  value={period}
                  onChange={(e) => setPeriod(e.target.value)}
                >
                  {[
                    "Last 3 months",
                    "Last 6 months",
                    "Last 12 months",
                    "Full history",
                  ].map((o) => (
                    <option key={o}>{o}</option>
                  ))}
                </select>
              </label>
            </div>
            <label className="control-label mt-4">
              Analysis scope
              <select
                className="input"
                value={scope}
                onChange={(e) => setScope(e.target.value)}
              >
                {["Entire repository", "Selected modules"].map((o) => (
                  <option key={o}>{o}</option>
                ))}
              </select>
            </label>
            {scope === "Selected modules" && (
              <fieldset className="mt-4">
                <legend className="mb-2 text-xs text-fg2">
                  Modules included in analysis
                </legend>
                <div className="flex flex-wrap gap-3">
                  {modules.map((module) => (
                    <label
                      key={module}
                      className="flex items-center gap-2 text-xs"
                    >
                      <input
                        type="checkbox"
                        checked={selectedModules.includes(module)}
                        onChange={() =>
                          setSelectedModules((previous) =>
                            previous.includes(module)
                              ? previous.filter((item) => item !== module)
                              : [...previous, module],
                          )
                        }
                      />
                      {module}
                    </label>
                  ))}
                </div>
              </fieldset>
            )}
          </Card>
          <Card>
            <CardTitle title="Analysis components" />
            <div className="grid gap-3 md:grid-cols-2">
              {([
                [
                  "Git",
                  "Churn, commit frequency, bug-fix history, co-change",
                  true,
                ],
                [
                  "Sonar",
                  "SonarQube Community Build findings, complexity, smells",
                  true,
                ],
                ["Arch", "Dependency graph, cycles, roots and leaves", true],
                [
                  "SATD",
                  "Self-admitted debt in comments (FIXME / TODO)",
                  false,
                ],
              ] as const).map(([k, d, req]) => (
                <button
                  key={k}
                  aria-pressed={on[k]}
                  disabled={req}
                  onClick={() =>
                    setOn((previous) => ({ ...previous, SATD: !previous.SATD }))
                  }
                  className={cx(
                    "rounded-2xl border p-4 text-left transition-all",
                    on[k]
                      ? "border-[#bfa8df] bg-[#906cc3] text-[#10051f]"
                      : "border-line bg-deep hover:border-linestrong",
                  )}
                >
                  <div className="mb-2 flex items-center justify-between">
                    <SrcChip s={k} off={!on[k]} />
                    <span
                      className={cx(
                        "flex h-5 w-5 items-center justify-center rounded-md border",
                        on[k]
                          ? "border-[#bfa8df] bg-[#906cc3] text-white"
                          : "border-linestrong",
                      )}
                    >
                      {on[k] && <Check size={12} />}
                    </span>
                  </div>
                  <p
                    className={cx(
                      "text-xs",
                      on[k] ? "text-[#10051f]" : "text-fg2",
                    )}
                  >
                    {d}
                  </p>
                  <p
                    className={cx(
                      "mono mt-2 text-[10px] uppercase tracking-wider",
                      on[k] ? "text-[#200b3f]" : "text-fg3",
                    )}
                  >
                    {req ? "Required" : "Optional"}
                  </p>
                </button>
              ))}
            </div>
          </Card>
        </div>
        <Card level={2}>
          <CardTitle
            title="Estimated pipeline"
            q="Duration is available after repository access is validated"
          />
          <ol className="relative space-y-0">
            {steps.map((s, i) => (
              <li
                key={s}
                className="relative flex items-center gap-3 pb-4 last:pb-0"
              >
                {i < steps.length - 1 && (
                  <span className="absolute left-[11px] top-6 h-full w-px bg-linestrong" />
                )}
                <span className="mono z-10 flex h-6 w-6 items-center justify-center rounded-full border border-linestrong bg-surface text-[10px]">
                  {i + 1}
                </span>
                <span className="text-sm">{s}</span>
              </li>
            ))}
          </ol>
          {!on.SATD && (
            <Info2>
              SATD is disabled. Self-admitted debt evidence will not be part of
              this snapshot
            </Info2>
          )}
        </Card>
      </div>
    </>
  )
}

const stColor: Record<string, string> = {
  Completed: "var(--ok)",
  Running: "var(--accent)",
  Queued: "var(--fg-3)",
  Failed: "var(--crit)",
  Skipped: "var(--fg-3)",
}
export function Monitor() {
  const { store, startAnalysis } = usePrototype()
  const [params, setParams] = useSearchParams()
  useEffect(() => {
    if (params.get("run") !== "1" || !store.analysis.target ||
        (params.get("repository") && params.get("repository") !== store.analysis.target)) return
    void startAnalysis(params.get("debt") ?? undefined)
    const next = new URLSearchParams(params)
    next.delete("run")
    setParams(next, { replace: true })
  }, [store.analysis.target, params.toString()])
  return <>
    <PageHeader eyebrow="Repository analysis" title="Analysis progress" desc={`${store.analysis.target} · ${store.analysis.branch} · ${store.analysis.scope}`} />
    <AnalysisProgress />
  </>
}
