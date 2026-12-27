import { useEffect, useRef, useState } from "react"
import { Play } from "lucide-react"
import { ApiError } from "./api/client"
import { createAnalysis, type AnalysisView } from "./api/analysis"
import { getBranches, getCommits, type BranchSummary, type CommitInfo, type GitHubRepository } from "./api/trackA"
import { selectAnalysis } from "./selectedAnalysis"
import { Button, Dialog, Info2 } from "./ui"

export default function CreateAnalysisDialog({ repository, onClose }: {
  repository: GitHubRepository
  onClose: () => void
}) {
  const owner = repository.fullName.split("/")[0]
  const [branches, setBranches] = useState<BranchSummary[]>([])
  const [branch, setBranch] = useState("")
  const [branchPage, setBranchPage] = useState(1)
  const [moreBranches, setMoreBranches] = useState(false)
  const [commits, setCommits] = useState<CommitInfo[]>([])
  const [commitPage, setCommitPage] = useState(1)
  const [moreCommits, setMoreCommits] = useState(false)
  const [sha, setSha] = useState("")
  const [loadingBranches, setLoadingBranches] = useState(true)
  const [loadingCommits, setLoadingCommits] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState("")
  const [created, setCreated] = useState<AnalysisView | null>(null)
  const [reload, setReload] = useState(0)
  const submission = useRef<{ fingerprint: string; key: string } | null>(null)
  const submittingRef = useRef(false)

  useEffect(() => {
    const controller = new AbortController()
    setLoadingBranches(true)
    setError("")
    getBranches(owner, repository.name, 1, 30, controller.signal).then((page) => {
      if (controller.signal.aborted) return
      setBranches(page.items)
      setMoreBranches(page.hasNext)
      setBranchPage(page.page)
      setBranch(page.items.find((item) => item.name === repository.defaultBranch)?.name ?? page.items[0]?.name ?? "")
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Branches could not be loaded.")
    }).finally(() => { if (!controller.signal.aborted) setLoadingBranches(false) })
    return () => controller.abort()
  }, [owner, repository.name, repository.defaultBranch, reload])

  useEffect(() => {
    if (!branch) return
    const controller = new AbortController()
    setLoadingCommits(true)
    setCommits([])
    setSha("")
    setMoreCommits(false)
    setError("")
    getCommits(owner, repository.name, branch, 1, 30, controller.signal).then((page) => {
      if (controller.signal.aborted) return
      setCommits(page.items)
      setSha(page.items[0]?.sha ?? "")
      setCommitPage(page.page)
      setMoreCommits(page.hasNext)
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Commits could not be loaded.")
    }).finally(() => { if (!controller.signal.aborted) setLoadingCommits(false) })
    return () => controller.abort()
  }, [owner, repository.name, branch, reload])

  async function loadMore(kind: "branches" | "commits") {
    setLoadingMore(true)
    setError("")
    try {
      if (kind === "branches") {
        const page = await getBranches(owner, repository.name, branchPage + 1)
        setBranches((current) => [...current, ...page.items])
        setBranchPage(page.page)
        setMoreBranches(page.hasNext)
      } else {
        const page = await getCommits(owner, repository.name, branch, commitPage + 1)
        setCommits((current) => [...current, ...page.items])
        setCommitPage(page.page)
        setMoreCommits(page.hasNext)
      }
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "More options could not be loaded.")
    } finally { setLoadingMore(false) }
  }

  async function submit() {
    if (!branch || !sha || submittingRef.current) return
    const request = { repository: repository.fullName, branch, commitSha: sha }
    const fingerprint = JSON.stringify(request)
    if (submission.current?.fingerprint !== fingerprint)
      submission.current = { fingerprint, key: crypto.randomUUID() }
    submittingRef.current = true
    setSubmitting(true)
    setError("")
    try {
      const analysis = await createAnalysis(request, submission.current.key)
      selectAnalysis(analysis.id)
      setCreated(analysis)
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 409)
        setError("This submission key conflicts with an earlier request. Close this dialog and start a new submission.")
      else if (failure instanceof ApiError && failure.status === 503)
        setError("The analysis service is unavailable. Retry this submission when it is ready.")
      else setError(failure instanceof Error ? failure.message : "Analysis could not be created.")
    } finally {
      submittingRef.current = false
      setSubmitting(false)
    }
  }

  return <Dialog title={`Create analysis · ${repository.fullName}`} onClose={() => { if (!submitting) onClose() }}>
    {created ? <div className="space-y-4" role="status">
      <p>Analysis #{created.id} was accepted. It is now the selected analysis.</p>
      <p className="text-sm text-fg3">Status · {created.status}</p>
      <div className="flex flex-wrap gap-2">
        <Button to={`/app/history?repo=${encodeURIComponent(repository.fullName)}`} onClick={onClose}>Open analysis history</Button>
        <Button variant="secondary" onClick={onClose}>Done</Button>
      </div>
    </div> : <div className="space-y-4">
      <label className="control-label">Branch
        <select className="input mono" value={branch} disabled={loadingBranches || submitting || loadingMore} onChange={(event) => setBranch(event.target.value)}>
          {!branch && <option value="">{loadingBranches ? "Loading branches…" : "No branches available"}</option>}
          {branches.map((item) => <option key={item.name} value={item.name}>{item.name}</option>)}
        </select>
      </label>
      {moreBranches && <Button size="sm" variant="secondary" disabled={loadingMore || submitting} onClick={() => void loadMore("branches")}>Load more branches</Button>}
      <label className="control-label">Commit
        <select className="input mono" value={sha} disabled={!branch || loadingCommits || submitting || loadingMore} onChange={(event) => setSha(event.target.value)}>
          {!sha && <option value="">{loadingCommits ? "Loading commits…" : "No commits available"}</option>}
          {commits.map((item) => <option key={item.sha} value={item.sha}>{item.sha.slice(0, 12)} · {item.message?.split("\n")[0] ?? "No commit message"}</option>)}
        </select>
      </label>
      {moreCommits && <Button size="sm" variant="secondary" disabled={loadingMore || submitting} onClick={() => void loadMore("commits")}>Load more commits</Button>}
      <div className="grid gap-3 md:grid-cols-2">
        <label className="control-label">Historical period<select className="input" disabled><option>Backend configured</option></select></label>
        <label className="control-label">Optional stages<select className="input" disabled><option>Backend configured</option></select></label>
      </div>
      <Info2>The backend analyzes the selected commit with its configured pipeline. Historical period and optional stages cannot be changed here.</Info2>
      {error && <div role="alert" className="text-sm text-med">{error} <Button size="sm" variant="tertiary" disabled={submitting} onClick={() => setReload((value) => value + 1)}>Reload options</Button></div>}
      <Button loading={submitting} disabled={!branch || !sha || loadingBranches || loadingCommits || loadingMore} onClick={() => void submit()}><Play size={15} />Create analysis</Button>
    </div>}
  </Dialog>
}
