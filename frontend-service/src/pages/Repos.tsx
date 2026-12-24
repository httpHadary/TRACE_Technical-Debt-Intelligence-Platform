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
import { hasServiceConnection, isAnalysisIntegrationAvailable, requestService } from "../integration"
import { isRequestAborted } from "../api/client"
import { Overview } from "./Insight"
import CreateAnalysisDialog from "../CreateAnalysisDialog"
import AnalysisProgress from "../AnalysisProgress"
import {
  getBranch,
  getBranches,
  getCommit,
  getCommits,
  getOrganizations,
  getRepositories,
  getRepository,
  syncAllRepositories,
  syncRepository,
  type BranchDetails,
  type BranchSummary,
  type CommitInfo,
  type GitHubRepository,
  type Organization,
  type RepositoryDetails,
} from "../api/trackA"

function requestFailure(failure: unknown, fallback: string) {
  return failure instanceof Error ? failure.message : fallback
}

function PrototypeRepositories() {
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
                      disabled={!isAnalysisIntegrationAvailable}
                      title="Analysis APIs are not integrated yet"
                      to={`/app/configure?repository=${r.name}`}
                    >
                      Configure analysis
                    </Button>
                    <Button size="sm" variant="secondary" disabled={!isAnalysisIntegrationAvailable} title="Analysis APIs are not integrated yet" to={`/app/monitor?repository=${r.name}&run=1`}>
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

export function Repositories() {
  const { store, refreshRepositories, update } = usePrototype()
  const [query, setQuery] = useState("")
  const [owner, setOwner] = useState("")
  const [organizations, setOrganizations] = useState<Organization[]>([])
  const [organizationError, setOrganizationError] = useState("")
  const [loading, setLoading] = useState(store.githubRepositories.length === 0 && !store.repositoryError)
  const [syncing, setSyncing] = useState(false)
  const [syncMessage, setSyncMessage] = useState("")
  const [selected, setSelected] = useState<GitHubRepository | null>(null)
  const [analysisRepository, setAnalysisRepository] = useState<GitHubRepository | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    getOrganizations(controller.signal)
      .then(setOrganizations)
      .catch((failure) => {
        if (!controller.signal.aborted)
          setOrganizationError(failure instanceof Error ? failure.message : "Organizations could not be loaded.")
      })
    if (store.githubRepositories.length === 0 && !store.repositoryError)
      void refreshRepositories().finally(() => setLoading(false))
    else setLoading(false)
    return () => controller.abort()
  }, [])

  const selectOwner = async (value: string) => {
    setOwner(value)
    setLoading(true)
    setSyncMessage("")
    try {
      const repositories = await getRepositories(value || undefined)
      update({ githubRepositories: repositories, repositoryError: "" })
    } catch (failure) {
      if (isRequestAborted(failure)) return
      update({ githubRepositories: [], repositoryError: failure instanceof Error ? failure.message : "Repositories could not be loaded." })
    } finally {
      setLoading(false)
    }
  }

  const syncAll = async () => {
    if (syncing) return
    setSyncing(true)
    setSyncMessage("")
    try {
      const result = await syncAllRepositories()
      setSyncMessage(`Synchronized ${result.repositoriesSynced} repositories; removed ${result.accessLinksRemoved} stale access links.`)
      setOwner("")
      await refreshRepositories()
    } catch (failure) {
      setSyncMessage(requestFailure(failure, "Repository synchronization failed."))
    } finally {
      setSyncing(false)
    }
  }

  const visibleRepositories = store.githubRepositories.filter((repository) =>
    `${repository.name} ${repository.fullName} ${repository.description ?? ""}`.toLowerCase().includes(query.toLowerCase()),
  )

  return (
    <>
      <PageHeader
        eyebrow="Workspace"
        title="Repositories"
        desc="GitHub repositories available to your authenticated account. Analysis results appear only after an analysis is integrated and completed."
        actions={<><Button size="md" variant="secondary" to="/app/history">Analysis history</Button><Button size="md" loading={syncing} disabled={syncing} onClick={syncAll}><RefreshCw size={16} />Synchronize all</Button></>}
      />
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <SearchBox value={query} onChange={setQuery} placeholder="Search repositories" />
        <label className="control-label"><span>Owner or organization</span><select className="input" aria-label="Owner or organization" value={owner} onChange={(event) => void selectOwner(event.target.value)}><option value="">All owners</option>{organizations.map((organization) => <option key={organization.id} value={organization.login}>{organization.login}</option>)}</select></label>
      </div>
      {syncMessage && <p className="mb-4 text-sm text-fg2" role="status">{syncMessage}</p>}
      {organizationError && <p className="mb-3 text-sm text-med" role="status">Organization filter unavailable: {organizationError}</p>}
      {store.repositoryError && (
        <ErrorState title="Repositories could not be accessed" desc={store.repositoryError} actions={<Button size="sm" onClick={() => { setLoading(true); void refreshRepositories().finally(() => setLoading(false)) }}>Retry</Button>} />
      )}
      {loading ? (
        <Skeleton />
      ) : store.repositoryError ? null : visibleRepositories.length === 0 ? (
        <Empty
          icon={<FolderGit2 size={24} />}
          title={query || owner ? "No repositories match" : "No accessible repositories"}
          desc={
            query || owner
              ? "Clear the search or choose another owner."
              : "No repositories are visible to this GitHub account. Check repository permissions or organization authorization."
          }
          cta={
            query || owner ? (
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  setQuery("")
                  void selectOwner("")
                }}
              >
                Clear filters
              </Button>
            ) : undefined
          }
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {visibleRepositories.map((repository) => (
            <Card key={repository.id} className="flex min-w-0 flex-col">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="mono truncate text-[15px] font-semibold">{repository.fullName}</div>
                  <p className="mt-2 line-clamp-3 text-sm text-fg2">{repository.description || "No description provided."}</p>
                </div>
                <span className="shrink-0 rounded-full border border-line px-2 py-1 text-[10px] uppercase text-fg2">{repository.visibility ?? (repository.isPrivate ? "private" : "public")}</span>
              </div>
              <div className="mt-4 flex flex-wrap gap-x-4 gap-y-2 text-xs text-fg3">
                <span className="flex items-center gap-1"><GitBranch size={13} />{repository.defaultBranch ?? "Default branch unavailable"}</span>
                <span>{repository.language ?? "Language unavailable"}</span>
                {repository.stars !== null && repository.stars !== undefined && <span>{repository.stars.toLocaleString()} stars</span>}
              </div>
              <div className="mt-auto flex flex-wrap gap-2 border-t border-line pt-4">
                <Button size="sm" variant="secondary" onClick={() => setSelected(repository)}>Browse details</Button>
                <Button size="sm" variant="tertiary" to={`/app/history?repo=${encodeURIComponent(repository.fullName)}`}>Analysis history</Button>
                <Button size="sm" onClick={() => setAnalysisRepository(repository)}>Create analysis</Button>
                <Button size="sm" variant="tertiary" disabled={!isAnalysisIntegrationAvailable} title="Analysis APIs are not integrated yet">Analysis</Button>
                <a className="button button-tertiary !h-8 !px-3 text-xs" href={repository.htmlUrl} target="_blank" rel="noreferrer">Open GitHub</a>
              </div>
            </Card>
          ))}
        </div>
      )}
      {selected && <GitHubRepositoryDetails repository={selected} onClose={() => setSelected(null)} onSynced={async () => { await refreshRepositories() }} />}
      {analysisRepository && <CreateAnalysisDialog repository={analysisRepository} onClose={() => setAnalysisRepository(null)} />}
    </>
  )
}

function GitHubRepositoryDetails({ repository, onClose, onSynced }: {
  repository: GitHubRepository
  onClose: () => void
  onSynced: () => Promise<void>
}) {
  const owner = repository.owner?.login ?? repository.fullName.split("/")[0]
  const [details, setDetails] = useState<RepositoryDetails | null>(null)
  const [branches, setBranches] = useState<BranchSummary[]>([])
  const [branch, setBranch] = useState(repository.defaultBranch ?? "main")
  const [branchDetails, setBranchDetails] = useState<BranchDetails | null>(null)
  const [commits, setCommits] = useState<CommitInfo[]>([])
  const [commitPage, setCommitPage] = useState(1)
  const [branchesPage, setBranchesPage] = useState(1)
  const [selectedCommit, setSelectedCommit] = useState<CommitInfo | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [syncMessage, setSyncMessage] = useState("")
  const [hasMoreBranches, setHasMoreBranches] = useState(false)
  const [hasMoreCommits, setHasMoreCommits] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    Promise.all([
      getRepository(owner, repository.name, controller.signal),
      getBranches(owner, repository.name, 1, 30, controller.signal),
    ]).then(([repoDetails, branchPage]) => {
      setDetails(repoDetails)
      setBranches(branchPage.items)
      setHasMoreBranches(branchPage.hasNext)
      const defaultBranch = repoDetails.repo.defaultBranch ?? repository.defaultBranch ?? branchPage.items[0]?.name ?? "main"
      setBranch(defaultBranch)
    }).catch((failure) => {
      if (!controller.signal.aborted) setError(requestFailure(failure, "Repository details could not be loaded."))
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false)
    })
    return () => controller.abort()
  }, [owner, repository.id])

  useEffect(() => {
    if (!branch) return
    const controller = new AbortController()
    setBusy(true)
    setError("")
    Promise.all([
      getBranch(owner, repository.name, branch, controller.signal),
      getCommits(owner, repository.name, branch, commitPage, 30, controller.signal),
    ]).then(([branchInfo, commitPageResult]) => {
      setBranchDetails(branchInfo)
      setCommits((existing) => commitPage === 1 ? commitPageResult.items : [...existing, ...commitPageResult.items])
      setHasMoreCommits(commitPageResult.hasNext)
    }).catch((failure) => {
      if (!controller.signal.aborted) setError(requestFailure(failure, "Branch history could not be loaded."))
    }).finally(() => {
      if (!controller.signal.aborted) setBusy(false)
    })
    return () => controller.abort()
  }, [owner, repository.id, branch, commitPage])

  const loadMoreBranches = async () => {
    if (busy) return
    setBusy(true)
    try {
      const next = await getBranches(owner, repository.name, branchesPage + 1, 30)
      setBranches((current) => [...current, ...next.items])
      setBranchesPage(next.page)
      setHasMoreBranches(next.hasNext)
    } catch (failure) {
      setError(requestFailure(failure, "More branches could not be loaded."))
    } finally { setBusy(false) }
  }

  const loadMoreCommits = () => {
    if (!busy && hasMoreCommits) setCommitPage((page) => page + 1)
  }

  const syncOne = async () => {
    if (busy) return
    setBusy(true)
    setError("")
    setSyncMessage("")
    try {
      const synced = await syncRepository(owner, repository.name)
      setSyncMessage(`Synchronized ${synced.fullName} (catalog ID ${synced.repositoryId}); languages: ${synced.languages.join(", ") || "none reported"}.`)
      await onSynced()
    } catch (failure) {
      setError(requestFailure(failure, "Repository synchronization failed."))
    } finally { setBusy(false) }
  }

  const openCommit = async (commit: CommitInfo) => {
    setSelectedCommit(commit)
    if (commit.additions == null || commit.deletions == null || commit.filesChanged == null) {
      try { setSelectedCommit(await getCommit(owner, repository.name, commit.sha)) }
      catch (failure) { setError(requestFailure(failure, "Commit details could not be loaded.")) }
    }
  }

  const languages = details?.languages ?? {}
  const languageTotal = Object.values(languages).reduce((total, bytes) => total + bytes, 0)
  return (
    <Dialog title={repository.fullName} onClose={onClose}>
      {loading ? <Skeleton /> : details ? <div className="space-y-4">
        <p className="text-sm text-fg2">{details.repo.description || "No description provided."}</p>
        <div className="flex flex-wrap gap-2 text-xs text-fg3">
          <span>{details.repo.visibility ?? (details.repo.isPrivate ? "Private" : "Public")}</span>
          <span>Default branch: {details.repo.defaultBranch ?? "Unknown"}</span>
          <span>Owner: {details.repo.owner?.login ?? owner}</span>
          <span>Permissions: {details.repo.permissions ? `pull ${details.repo.permissions.pull ?? "unknown"} · push ${details.repo.permissions.push ?? "unknown"} · admin ${details.repo.permissions.admin ?? "unknown"}` : "not supplied"}</span>
        </div>
        <Card><CardTitle title="Languages" />{Object.keys(languages).length === 0 || languageTotal <= 0 ? <p className="text-sm text-fg3">Language breakdown unavailable.</p> : <div className="space-y-2">{Object.entries(languages).map(([name, bytes]) => <div key={name} className="flex justify-between text-xs"><span>{name}</span><span>{(bytes / languageTotal * 100).toFixed(1)}%</span></div>)}</div>}</Card>
        <div className="flex flex-wrap items-end gap-3">
          <label className="control-label min-w-48 flex-1">Branch<select className="input mono" value={branch} onChange={(event) => { setBranch(event.target.value); setCommitPage(1); setCommits([]) }}>{branches.map((item) => <option key={item.name} value={item.name}>{item.name}{item.isProtected ? " · protected" : ""}</option>)}</select></label>
          <Button size="sm" loading={busy} disabled={busy} onClick={syncOne}><RefreshCw size={14} />Sync repository</Button>
        </div>
        {branchDetails && <p className="text-xs text-fg3">{branchDetails.isDefault ? "Default branch" : "Branch"} · {branchDetails.head?.sha?.slice(0, 12) ?? "No head commit"}{branchDetails.aheadOfDefault !== null ? ` · ${branchDetails.aheadOfDefault} ahead / ${branchDetails.behindDefault} behind default` : ""}</p>}
        {error && <p role="status" className="text-sm text-med">{error}{error.includes("rate limit") && " Check the Retry-After response before retrying."}</p>}
        {syncMessage && <p role="status" className="text-sm text-fg2">{syncMessage}</p>}
        <Card><CardTitle title="Commits" />{commits.length === 0 ? <p className="text-sm text-fg3">No commits returned for this branch.</p> : <div className="space-y-2">{commits.map((commit) => <button key={commit.sha} className="block w-full rounded-lg border border-line p-3 text-left hover:border-accent" onClick={() => void openCommit(commit)}><span className="mono text-xs">{commit.sha.slice(0, 12)}</span><span className="ml-2 text-xs text-fg3">{commit.authorLogin || commit.authorName || "Unknown author"}</span><p className="mt-1 line-clamp-2 text-sm">{commit.message || "No commit message"}</p></button>)}</div>}{hasMoreCommits && <Button size="sm" variant="secondary" disabled={busy} onClick={loadMoreCommits}>Load more commits</Button>}</Card>
        {hasMoreBranches && <Button size="sm" variant="secondary" disabled={busy} onClick={() => void loadMoreBranches()}>Load more branches</Button>}
        {selectedCommit && <Card><CardTitle title="Commit details" right={<Button size="sm" variant="tertiary" onClick={() => setSelectedCommit(null)}>Close</Button>} /><p className="mono text-xs">{selectedCommit.sha}</p><p className="mt-2 text-sm">{selectedCommit.message || "No commit message"}</p><p className="mt-2 text-xs text-fg3">{selectedCommit.additions ?? "—"} additions · {selectedCommit.deletions ?? "—"} deletions · {selectedCommit.filesChanged ?? "—"} files changed</p></Card>}
      </div> : <Empty icon={<FolderGit2 size={24} />} title="Repository details unavailable" desc={error || "The backend did not return repository details."} />}
    </Dialog>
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
              disabled={!isAnalysisIntegrationAvailable}
              title="Analysis APIs are not integrated yet"
              to={`/app/configure?repository=${r.name}`}
            >
              <Settings2 size={16} />
              Configure analysis
            </Button>
            <Button size="md" disabled={!isAnalysisIntegrationAvailable} title="Analysis APIs are not integrated yet" to={`/app/monitor?repository=${r.name}&run=1`}>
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
            disabled={!isAnalysisIntegrationAvailable || (scope === "Selected modules" && !selectedModules.length)}
            title="Analysis APIs are not integrated yet"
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
      {!isAnalysisIntegrationAvailable && <Info2>Analysis configuration is visible for review, but analysis APIs are not connected. Saving or running an analysis is disabled; no sample results are presented as live data.</Info2>}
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
  return <>
    <PageHeader eyebrow="Repository analysis" title="Analysis progress" desc="Monitor the selected analysis and its stages." />
    <AnalysisProgress />
  </>
}
