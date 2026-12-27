import { useEffect, useMemo, useRef, useState } from "react"
import { useSearchParams } from "react-router"
import { ArrowUpRight, Check, ChevronDown, ChevronUp, FileCode2, GitPullRequest, ShieldCheck } from "lucide-react"
import { Button, Card, CardTitle, PageHeader, RiskBadge, Priority, Select, Dialog, Info2, SearchBox, ErrorState, Stat, SrcList, Delta, useToast } from "./ui"
import { usePrototype, type Proposal } from "./Prototype"
import { useRepositoryData } from "./RepositoryData"
import { hasServiceConnection, isAnalysisIntegrationAvailable, requestService } from "./integration"
import { prepareProposal } from "./repository"
import { parseDiff } from "./codeDiff"
import { applyFilePatch, needsOriginalSource, summarizeReview } from "./patchReview"
import CodeDiff from "./CodeDiffView"
import { validateGitHubWrite, validatePullRequestUrl, validateVerificationMetrics } from "./remediationWorkflow"
import type { HunkDecision } from "./diff"

function workspaceReview(proposal: Parameters<typeof summarizeReview>[0]) {
  const summary = summarizeReview(proposal)
  const reviewed = summary.files.filter((file) => proposal.reviewedFiles?.includes(file.path)).length
  return { ...summary, reviewed, ready: summary.ready && reviewed === summary.files.length }
}

// Keep the prototype workspace selection separate from repository-wide proposals.
function workspaceProposal(proposal: Proposal): Proposal {
  if (hasServiceConnection || proposal.commit) return proposal
  const files = parseDiff(proposal.diff ?? "")
  const first = files[0]
  if (!first) return proposal
  const diff = `--- ${first.oldPath === "/dev/null" ? "/dev/null" : `a/${first.oldPath}`}\n+++ ${first.newPath === "/dev/null" ? "/dev/null" : `b/${first.newPath}`}\n${first.hunks.map((hunk) => `@@ -${hunk.beforeStart},${hunk.beforeCount} +${hunk.afterStart},${hunk.afterCount} @@\n${hunk.raw.join("\n")}`).join("\n")}`
  return {
    ...proposal, diff, files: [first.path], prototypeData: "customer-validator-v2",
    hunkDecisions: Object.fromEntries(Object.entries(proposal.hunkDecisions ?? {}).filter(([id]) => first.hunks.some((hunk) => hunk.id === id))),
    reviewedFiles: proposal.reviewedFiles?.filter((path) => path === first.path),
    originalSources: proposal.originalSources?.[first.path] ? { [first.path]: proposal.originalSources[first.path] } : {},
    ...(files.length > 1 ? { state: "Suggested", acceptedDiff: undefined, approvedDiff: undefined, patchValidation: undefined, prototypeSubmission: undefined } : {}),
  }
}

export default function RemediationWorkspace() {
  const toast = useToast()
  const [params, setParams] = useSearchParams()
  const { repository, debts, snapshots, repositoryFilePath } = useRepositoryData()
  const prototype = usePrototype()
  const { plan } = prototype
  const [localProposals, setLocalProposals] = useState<Record<string, Proposal>>({})
  const current = debts.find((debt) => debt.id === params.get("items")?.split(",")[0]) ?? debts[0]
  const workspaceKey = `${repository.name}/${current.id}`
  const store = { ...prototype.store, proposals: { ...prototype.store.proposals,
    ...(localProposals[workspaceKey] ? { [current.id]: localProposals[workspaceKey] } : {}),
  } }
  const update: typeof prototype.update = (changes) => {
    if (hasServiceConnection) { prototype.update(changes); return }
    const next = changes.proposals?.[current.id]
    if (next) setLocalProposals((previous) => ({ ...previous, [workspaceKey]: next }))
  }
  const sourceProposal = store.proposals[current.id]
  const proposal = useMemo(() => sourceProposal ? workspaceProposal(sourceProposal) : undefined, [sourceProposal])
  const saveProposal = (next: Proposal) => update({ proposals: { ...store.proposals, [current.id]: next } })
  const review: typeof prototype.review = (id, state, extra = {}) => {
    if (hasServiceConnection) { prototype.review(id, state, extra); return }
    if (!proposal || id !== current.id) return
    const summary = workspaceReview(proposal)
    if (["Reviewed", "Approved"].includes(state) && !summary.ready) return
    if (state === "Approved" && proposal.state !== "Reviewed") return
    saveProposal({ ...proposal, ...extra, state,
      ...(["Reviewed", "Approved"].includes(state) ? { acceptedDiff: summary.patch } : {}),
      ...(state === "Approved" ? { approvedDiff: summary.patch } : {}),
      events: [...(proposal.events ?? []), { state, when: new Date().toISOString(), actor: prototype.store.user ?? "Human reviewer" }],
    })
  }
  const decideHunks = (id: string, ids: string[], decision: HunkDecision, all = false) => {
    if (!proposal || id !== current.id || proposal.commit) return
    const valid = new Set(parseDiff(proposal.diff ?? "").flatMap((file) => file.hunks.map((hunk) => hunk.id)))
    if (!ids.length || ids.some((id) => !valid.has(id))) return
    if (hasServiceConnection) prototype.decideHunks(id, ids, decision)
    else {
    saveProposal({ ...proposal, state: "Suggested", acceptedDiff: undefined, approvedDiff: undefined, patchValidation: undefined, prototypeSubmission: undefined,
      selectionVersion: (proposal.selectionVersion ?? 0) + 1,
      hunkDecisions: { ...proposal.hunkDecisions, ...Object.fromEntries(ids.map((id) => [id, decision])) } })
    }
    setSuccess(undefined)
    if (decision === "Accepted") toast(all ? "All changes accepted for this file" : "Change accepted")
  }
  const reviewFile = (id: string, path: string) => {
    if (hasServiceConnection) { prototype.reviewFile(id, path); return }
    if (proposal && id === current.id) saveProposal({ ...proposal, reviewedFiles: [...new Set([...(proposal.reviewedFiles ?? []), path])] })
  }
  const latest = snapshots[snapshots.length - 1], previous = snapshots[snapshots.length - 2]
  const files = useMemo(() => parseDiff(proposal?.diff ?? ""), [proposal?.diff])
  const [selected, setSelected] = useState(files[0]?.path ?? "")
  const file = files.find((entry) => entry.path === selected) ?? files[0]
  const [busy, setBusy] = useState("")
  const [error, setError] = useState("")
  const [confirm, setConfirm] = useState(false)
  const [details, setDetails] = useState(false)
  const [note, setNote] = useState("")
  const [explanation, setExplanation] = useState(false)
  const [finalReview, setFinalReview] = useState(false)
  const [prTitle, setPrTitle] = useState(`Remediate ${current.file}`)
  const [description, setDescription] = useState(current.title)
  const [commitMessage, setCommitMessage] = useState(`refactor: remediate ${current.file}`)
  const [success, setSuccess] = useState<{ url?: string; title: string; branch: string; base: string }>()
  const submitting = useRef(false)
  const controller = useRef<AbortController | null>(null)
  useEffect(() => {
    setBusy(""); setNote(""); setDetails(false); setSuccess(undefined)
    setPrTitle(`Remediate ${current.file}`); setDescription(current.title); setCommitMessage(`refactor: remediate ${current.file}`)
    return () => controller.current?.abort()
  }, [repository.name, current.id])
  useEffect(() => { setSelected(files[0]?.path ?? ""); setError(""); setConfirm(false); setFinalReview(false); setExplanation(false) }, [repository.name, current.id, proposal?.revision])
  const summary = useMemo(() => workspaceReview(proposal ?? {}), [proposal])
  const reviewed = summary.files.length > 0 && summary.reviewed === summary.files.length
  const canDecide = !!proposal && !proposal.commit && ["Suggested", "Reviewed", "Approved", "Apply failed"].includes(proposal.state) && !busy
  const validation = proposal?.patchValidation
  const prototypeMode = !hasServiceConnection
  const validated = validation?.valid === true && validation.patch === summary.patch && validation.baseCommit === proposal?.baseCommit
  const canSubmit = (prototypeMode || (validated && !!validation?.canWrite && !proposal?.prototypeData)) && summary.ready &&
    !!prTitle.trim() && !!description.trim() && !!commitMessage.trim() && !busy &&
    !proposal?.pullRequest && proposal?.prototypeSubmission?.patch !== summary.patch &&
    ["Reviewed", "Approved", "Apply failed", "Applied"].includes(proposal?.state ?? "")
  const reviewReason = summary.pending ? "Resolve all pending changes before continuing" : !reviewed ? "Mark all required files reviewed before continuing" : !summary.accepted ? "Accept at least one change before continuing" : summary.problems.length ? "Resolve patch validation issues before continuing" : ""
  const planned = store.plans[current.id] === "Planned"
  const approved = (proposal?.state === "Approved" || proposal?.state === "Apply failed") && summary.ready && proposal.approvedDiff === summary.patch && (validated || prototypeMode)
  const merged = proposal?.pullRequestState === "Merged"
  const verified = proposal?.state === "Verified"
  const run = store.runs.find((item) => item.id === proposal?.analysisRun)
  const additions = summary.additions, deletions = summary.deletions
  const branch = `techdebt360/${current.id.toLowerCase()}`
  const historical = proposal?.verification?.runId === latest.id
  const comparison = proposal?.verification?.metrics ?? (verified && historical ? {
    risk: { before: previous.risk, after: latest.risk },
    complexity: { before: previous.cx, after: latest.cx },
    smells: { before: previous.smells, after: latest.smells },
    cycles: { before: previous.cycles, after: latest.cycles },
    effort: { before: previous.effort, after: latest.effort },
  } : undefined)
  const state = prototypeMode && proposal?.prototypeSubmission?.patch === summary.patch ? "Change request saved locally · not sent to GitHub" : busy === "apply" || proposal?.state === "Applying" ? "Applying approved changes" : busy === "pull-request" || busy === "submit" ? "Creating pull request…" : verified ? "Verified" : merged ? run?.status === "Completed" ? "Analysis completed · verification pending" : "Merged · re-analysis required" : proposal?.pullRequest ? `Pull Request created · ${proposal.pullRequestState === "Approved" ? "Approved" : proposal.pullRequestState === "Changes requested" ? "Changes requested" : proposal.pullRequestState === "Closed" ? "Closed" : "Review pending"}` : proposal?.commit ? "Committed · create Pull Request" : approved ? "Changes approved" : proposal?.state === "Reviewed" ? "Changes reviewed" : proposal?.state === "Rejected" ? "Rejected" : proposal?.state === "Changes requested" ? "Changes requested" : "Pending review"

  const operation = async (action: string, source = proposal): Promise<Proposal | undefined> => {
    setBusy(action); setError("")
    const abort = new AbortController()
    controller.current = abort
    try {
      if (!hasServiceConnection && action === "propose") {
        const next = prepareProposal(current, (source?.revision ?? 0) + 1, repository.name)
        update({ proposals: { ...store.proposals, [current.id]: next }, proposalHistory: source ? [source, ...store.proposalHistory] : store.proposalHistory })
        return next
      }
      const write = action === "apply" || action === "pull-request"
      if (write && source?.prototypeData) throw new Error("Local example code cannot be submitted as a real GitHub change.")
      const selectedReview = summarizeReview(source ?? {})
      if (write && (!source || !selectedReview.ready || source.approvedDiff !== selectedReview.patch || !source.patchValidation?.valid || !source.patchValidation.canWrite || source.patchValidation.patch !== selectedReview.patch || !["Approved", "Apply failed", "Applied"].includes(source.state)))
        throw new Error("Review every changed file and approve this revision before applying changes.")
      const result = await requestService<Proposal>(`remediation/${current.id}/${action}`, {
        repository: repository.name, targetBranch: store.analysis.branch,
        remediationBranch: branch, snapshot: latest.id, revision: source?.revision,
        baseCommit: source?.baseCommit, approvedDiff: write ? source?.approvedDiff : undefined,
        validationId: source?.patchValidation?.validationId,
        reviewedFiles: write && selectedReview.ready ? selectedReview.files.map((file) => file.path) : source?.reviewedFiles,
        hunkDecisions: source?.hunkDecisions, selectionVersion: source?.selectionVersion,
        commit: source?.commit, pullRequest: source?.pullRequest,
        analysisRun: source?.analysisRun, note,
        ...(write ? { title: prTitle.trim(), description: description.trim(), commitMessage: commitMessage.trim() } : {}),
        idempotencyKey: `${repository.name}/${current.id}/r${source?.revision ?? 0}/s${source?.selectionVersion ?? 0}/${action}`,
      }, abort.signal)
      if (result.debtId !== current.id || result.repository !== repository.name || !result.id || !result.diff || !parseDiff(result.diff).length || !result.baseCommit || !result.events?.length || !Number.isInteger(result.revision) || result.revision < 1)
        throw new Error("The change result could not be confirmed. Refresh its status before retrying.")
      if (result.pullRequest) validatePullRequestUrl(result.pullRequest, repository)
      if (result.verification?.metrics || action === "verify") validateVerificationMetrics(result.verification?.metrics)
      if (action === "propose" && (result.state !== "Suggested" || result.commit || result.pullRequest || result.verification))
        throw new Error("A new proposal must be reviewed before any GitHub change or verification.")
      if (action === "propose" && source && result.revision <= source.revision)
        throw new Error("A revised proposal must have a new revision and be reviewed again.")
      if (action !== "propose" && source && (result.revision !== source.revision || result.diff !== (source.approvedDiff ?? source.acceptedDiff ?? source.diff) || result.baseCommit !== source.baseCommit))
        throw new Error("The proposal changed. Review and approve the new revision before continuing.")
      if (action === "status" && (!source || !["Applying", "Applied", "Apply failed"].includes(source.state) || !["Applying", "Applied", "Apply failed"].includes(result.state) || result.branch !== branch || (source.commit && result.commit !== source.commit) || (result.state === "Applied" && !result.commit)))
        throw new Error("GitHub status did not confirm the approved remediation change.")
      if (write) validateGitHubWrite(result, source!, repository, store.analysis.branch, action)
      if (result.state === "Verified" && source?.state !== "Verified" && action !== "verify")
        throw new Error("Improvement must be confirmed through post-merge evidence verification.")
      if (action === "verify" && (!merged || !source?.mergeCommit || run?.commit !== source.mergeCommit || run?.debtId !== current.id || run?.target !== repository.name || run?.status !== "Completed" || !result.verification || result.verification.runId !== run.id || !["Verified", "Not improved"].includes(result.state) || (result.state === "Verified") !== (result.verification.outcome === "Improved")))
        throw new Error("Verification requires matched post-merge analysis evidence.")
      const sameRevision = action !== "propose" && result.revision === source?.revision
      const next = { ...result,
        ...(sameRevision ? { diff: source?.diff, acceptedDiff: source?.acceptedDiff, approvedDiff: source?.approvedDiff, hunkDecisions: source?.hunkDecisions, selectionVersion: source?.selectionVersion, originalSources: source?.originalSources, patchValidation: source?.patchValidation } : { hunkDecisions: {}, acceptedDiff: undefined, approvedDiff: undefined, patchValidation: undefined }),
        reviewedFiles: sameRevision ? source?.reviewedFiles ?? [] : [], analysisRun: result.analysisRun ?? source?.analysisRun,
        events: sameRevision ? [...(source?.events ?? []), ...result.events!.filter((event) => !source?.events?.some((previous) => previous.state === event.state && previous.when === event.when))] : result.events,
      }
      update({ proposals: { ...store.proposals, [current.id]: next }, proposalHistory: source && next.revision !== source.revision ? [source, ...store.proposalHistory] : store.proposalHistory, ...(next.state === "Verified" ? { plans: { ...store.plans, [current.id]: "Verified" } } : {}) })
      return next
    } catch (failure) {
      if (!abort.signal.aborted) setError(failure instanceof Error ? failure.message : "This operation could not be confirmed. Retry.")
    } finally {
      if (!abort.signal.aborted && !submitting.current) setBusy("")
    }
  }
  const createChange = async () => {
    if (!canSubmit || !proposal || submitting.current || branch === store.analysis.branch) return
    submitting.current = true
    setBusy("submit"); setError("")
    const approvedProposal: Proposal = { ...proposal, state: proposal.commit ? "Applied" : "Approved", acceptedDiff: summary.patch, approvedDiff: summary.patch }
    try {
      if (prototypeMode) {
        await new Promise((resolve) => window.setTimeout(resolve, 400))
        saveProposal({ ...approvedProposal, prototypeSubmission: { patch: summary.patch, when: new Date().toISOString() } })
        setSuccess({ title: prTitle.trim(), branch, base: store.analysis.branch })
        setConfirm(false)
      } else {
        saveProposal(approvedProposal)
        const applied = proposal.commit ? approvedProposal : await operation("apply", approvedProposal)
        const result = applied?.pullRequest ? applied : applied?.commit ? await operation("pull-request", applied) : undefined
        if (result?.pullRequest) {
          setSuccess({ url: result.pullRequest, title: prTitle.trim(), branch: result.branch ?? branch, base: store.analysis.branch })
          setConfirm(false)
        } else if (applied?.state === "Applying") setError("GitHub is still processing the change. Refresh its status before retrying.")
      }
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "The change request could not be saved. Try again.")
    } finally {
      submitting.current = false; setBusy("")
    }
  }
  const validatePatch = async () => {
    if (!proposal || !summary.ready || !hasServiceConnection) return
    setBusy("validate"); setError("")
    const abort = new AbortController(); controller.current = abort
    try {
      const result = await requestService<NonNullable<Proposal["patchValidation"]>>(`remediation/${current.id}/validate`, {
        repository: repository.name, targetBranch: store.analysis.branch, baseCommit: proposal.baseCommit,
        revision: proposal.revision, selectionVersion: proposal.selectionVersion, acceptedDiff: summary.patch,
      }, abort.signal)
      if (abort.signal.aborted) return
      if (result.valid !== true || result.patch !== summary.patch || result.baseCommit !== proposal.baseCommit || typeof result.validationId !== "string" || !result.validationId.trim() || typeof result.canWrite !== "boolean")
        throw new Error("The selected patch could not be validated against its source and dependencies. GitHub submission is blocked.")
      update({ proposals: { ...store.proposals, [current.id]: { ...proposal, patchValidation: result } } })
      if (!result.canWrite) setError("GitHub write permission is required for this repository. The accepted patch has not been submitted.")
    } catch (failure) { if (!abort.signal.aborted) setError((failure as Error).message) }
    finally { if (!abort.signal.aborted) setBusy("") }
  }
  const loadOriginal = async () => {
    if (!proposal || !file) return
    setBusy("source"); setError("")
    const abort = new AbortController(); controller.current = abort
    try {
      const result = await requestService<{ path: string; baseCommit: string; content: string }>(`remediation/${current.id}/source`, {
        repository: repository.name, path: file.path, baseCommit: proposal.baseCommit,
      }, abort.signal)
      if (abort.signal.aborted) return
      if (result.path !== file.path || result.baseCommit !== proposal.baseCommit || typeof result.content !== "string" || !result.content.trim())
        throw new Error("The original source could not be loaded for the pinned revision.")
      applyFilePatch(file, result.content)
      update({ proposals: { ...store.proposals, [current.id]: { ...proposal, state: "Suggested", originalSources: { ...proposal.originalSources, [file.path]: result.content }, acceptedDiff: undefined, approvedDiff: undefined, patchValidation: undefined } } })
    } catch (failure) { if (!abort.signal.aborted) setError((failure as Error).message) }
    finally { if (!abort.signal.aborted) setBusy("") }
  }
  const openGitHub = (path: string) => window.open(`https://github.com/${encodeURIComponent(repository.owner)}/${encodeURIComponent(repository.name)}/blob/${encodeURIComponent(proposal?.commit ?? proposal?.baseCommit ?? latest.commit)}/${path.split("/").map(encodeURIComponent).join("/")}`, "_blank", "noopener,noreferrer")
  const workflow = [
    ["Code review", reviewed && !summary.pending], ["Human approval", approved || proposal?.state === "Applying" || !!proposal?.commit],
    ["GitHub change / PR", !!proposal?.pullRequest || verified], ["GitHub review / merge", merged || verified],
    ["Re-analysis", run?.status === "Completed" || verified], ["Verification", verified],
  ] as const

  return <>
    <PageHeader eyebrow={`${repository.owner}/${repository.name} · ${store.analysis.branch}`} title="Remediation workspace" desc="Review the code. Approve the revision. Create a Pull Request. Verify the result." actions={<Button size="sm" variant="secondary" to="/app/backlog">Open backlog</Button>} />
    <Card className="mb-4">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 flex-1"><CardTitle title={current.title} q={`${current.id} · ${current.file}`} /></div>
        <div className="ml-auto flex shrink-0 items-start gap-3"><Select label="Debt item" value={current.id} onChange={(id) => setParams({ items: id })} options={debts.map((debt) => debt.id)} /><RiskBadge risk={current.risk} /></div>
      </div>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 flex flex-1 flex-wrap items-center gap-3 text-xs text-fg2"><Priority p={current.priority} /><span>Impact {current.impact} · estimated effort {current.hours}h</span><span className="font-semibold text-accent">{state}</span></div>
        <Button size="sm" variant="tertiary" className="ml-auto shrink-0" disabled={verified} onClick={() => plan([current.id], planned ? "Not started" : "Planned")}>{verified ? "Verified" : planned ? "Unplan" : "Add to plan"}</Button>
      </div>
    </Card>
    <div role="list" aria-label="Remediation workflow" className="mb-4 grid gap-2 md:grid-cols-3 lg:grid-cols-6">
      {workflow.map(([label, complete], index) => <div role="listitem" key={label} className={`flex items-center gap-2 rounded-xl border p-3 text-xs ${complete ? "border-line text-ok" : index === workflow.findIndex(([, done]) => !done) ? "selection-active" : "border-line text-fg3"}`}>{complete ? <Check size={14} /> : <span className="mono">{index + 1}</span>}{label}</div>)}
    </div>
    {error && <div className="mb-4"><ErrorState title="Remediation operation could not be confirmed" desc={error} actions={<><Button size="sm" variant="secondary" onClick={() => setError("")}>Return to code review</Button>{proposal?.commit && <Button size="sm" onClick={() => void operation("status")}>Refresh GitHub status</Button>}</>} /></div>}
    <Card level={3} className="mb-4">
      <CardTitle title="AI proposed code changes" q={`${files.length} ${files.length === 1 ? "file" : "files"} changed · revision ${proposal?.revision ?? "—"} · base ${proposal?.baseCommit ?? latest.commit}`} right={<span className="mono text-sm">Accepted <span className="text-ok">+{additions}</span><span className="ml-3 text-crit">−{deletions}</span></span>} />
      <div className="mb-4">
        <Button size="sm" variant="tertiary" className="explain-changes" aria-expanded={explanation} aria-controls="change-explanation" onClick={() => setExplanation(!explanation)}>{explanation ? "Hide explanation" : "Explain changes"}{explanation ? <ChevronUp size={14} /> : <ChevronDown size={14} />}</Button>
        {explanation && <div id="change-explanation" className="mt-3 space-y-2 text-sm text-fg2"><div>{proposal?.recommendation ?? "Prepare an evidence-grounded proposal to begin code review."}</div><div className="text-xs text-fg3">Evidence: {current.src.join(", ")} · complexity {current.cx} · churn {current.churn} · {current.bugfix} bug-fix commits. Expected benefit: reduce concentrated maintenance pressure while preserving behavior. Review callers and regression tests; selective changes may have cross-file dependencies. Rejected changes will not be applied.</div></div>}
      </div>
      {file ? <div className="grid items-start gap-4 lg:grid-cols-4">
        <div className="space-y-2 lg:col-span-1">
          <div className="eyebrow mb-3">Changed files · {summary.reviewed}/{files.length} reviewed</div>
          {files.map((entry) => {
            const acceptedHunks = entry.hunks.filter((hunk) => proposal?.hunkDecisions?.[hunk.id] === "Accepted")
            const resolved = entry.hunks.every((hunk) => !!proposal?.hunkDecisions?.[hunk.id])
            const inspected = proposal?.reviewedFiles?.includes(entry.path)
            const selectedLines = acceptedHunks.flatMap((hunk) => hunk.lines)
            return <Button key={entry.path} size="sm" variant="secondary" title={entry.path} selected={entry.path === file.path} className="remediation-file-button w-full min-w-0 text-left" onClick={() => setSelected(entry.path)}>
              <FileCode2 size={15} className="mt-1 shrink-0" />
              <span className="min-w-0 flex-1"><span className="block break-all font-semibold">{entry.path.split("/").pop()}</span>
                <span className="mt-1 flex flex-wrap gap-x-2 gap-y-1 text-xs"><span>{entry.status}</span><span className="text-ok">+{selectedLines.filter((line) => line.kind === "added").length}</span><span className="text-crit">−{selectedLines.filter((line) => line.kind === "removed").length}</span><span>{acceptedHunks.length}/{entry.hunks.length} accepted</span><span>{inspected ? "Reviewed" : resolved ? acceptedHunks.length ? "Accepted" : "Rejected" : "Pending review"}</span></span>
                {resolved && !acceptedHunks.length && <span className="mt-1 block text-xs">No changes selected</span>}
              </span>{inspected && <Check size={14} className="mt-1 shrink-0" />}
            </Button>
          })}
        </div>
        <div className="min-w-0 space-y-3 lg:col-span-3">
          <CodeDiff key={`${proposal?.id}:${proposal?.revision}:${file.path}`} file={file} decisions={proposal?.hunkDecisions} originalSource={proposal?.originalSources?.[file.path]} canDecide={canDecide} onDecision={(hunk, decision) => decideHunks(current.id, [hunk], decision)} />
          {needsOriginalSource(file, proposal?.originalSources) && <div className="flex flex-wrap items-center gap-3"><Info2>Needs attention — original source is unavailable. Acceptance alone cannot validate this file.</Info2><Button size="sm" variant="secondary" loading={busy === "source"} disabled={!!busy || !canDecide} onClick={() => void loadOriginal()}>Load original source</Button></div>}
          {file.hunks.every((hunk) => proposal?.hunkDecisions?.[hunk.id] === "Rejected") && <Info2>No changes selected — this file is excluded from the final patch.</Info2>}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="text-xs text-fg3">Java · review behavior, callers, tests and compatibility</span>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" disabled={!canDecide} onClick={() => decideHunks(current.id, file.hunks.map((hunk) => hunk.id), "Accepted", true)}>Accept all changes</Button>
              <Button size="sm" variant="secondary" disabled={!canDecide} onClick={() => decideHunks(current.id, file.hunks.map((hunk) => hunk.id), "Rejected")}>Reject all changes</Button>
              <Button size="sm" variant="tertiary" onClick={() => openGitHub(file.path)}>Open in GitHub <ArrowUpRight size={14} /></Button>
              <Button size="sm" variant="secondary" disabled={!canDecide || proposal?.reviewedFiles?.includes(file.path)} onClick={() => reviewFile(current.id, file.path)}><Check size={14} />{proposal?.reviewedFiles?.includes(file.path) ? "File reviewed" : "Mark file reviewed"}</Button>
            </div>
          </div>
        </div>
      </div> : <Button onClick={() => void operation("propose")} loading={!!busy}>Prepare proposed changes</Button>}
      <div className="mt-5 space-y-4 border-t border-line pt-5">
        <CardTitle title="Final change set" q="Only accepted hunks are included. Rejected changes will not be applied." />
        <div className="grid grid-cols-2 gap-4 md:grid-cols-3"><Stat label="Files proposed" value={files.length} /><Stat label="Files reviewed" value={`${summary.reviewed}/${files.length}`} /><Stat label="Files included" value={summary.included} /><Stat label="Accepted hunks" value={summary.accepted} /><Stat label="Rejected hunks" value={summary.rejected} /><Stat label="Accepted patch" value={`+${additions} / −${deletions}`} /></div>
        <div role="status" className="space-y-2 text-xs text-fg2">
          {summary.pending > 0 && <Info2>{summary.pending} hunks pending review. Resolve each hunk; marking a file reviewed does not accept its changes.</Info2>}
          {!summary.accepted && <Info2>No accepted changes. Select at least one change to create a final patch.</Info2>}
          {summary.problems.map((problem) => <div key={problem} className="break-all text-med">Needs attention — {problem}</div>)}
          {prototypeMode && <Info2>GitHub is not connected. You can review and save the change request locally; no branch, commit or Pull Request will be created on GitHub.</Info2>}
          {!hasServiceConnection && !prototypeMode && <Info2>GitHub submission is unavailable. Connect the service to validate the accepted patch and confirm repository write permissions.</Info2>}
          {summary.ready && !validated && !prototypeMode && <Info2>The selected diff is structurally valid. Source, syntax and cross-file dependencies still require server validation before approval.</Info2>}
          {validated && <Info2>{validation?.canWrite ? "Accepted patch validated against its pinned source; GitHub write permissions confirmed." : "Patch validated, but repository write permissions are missing."}</Info2>}
        </div>
        <div className="flex flex-wrap items-center gap-3">
        <Button size="md" disabled={!canDecide || !summary.ready} onClick={() => setFinalReview(true)}>Review accepted changes</Button>
        {reviewReason && <span className="text-xs text-fg3">{reviewReason}</span>}
        <Button size="sm" variant="tertiary" disabled={!proposal || !["Suggested", "Reviewed", "Approved"].includes(proposal.state) || !!busy} onClick={() => review(current.id, "Rejected")}>Reject</Button>
        </div>
      </div>
    </Card>
    <div className="mb-4 grid gap-4 lg:grid-cols-2">
      <Card><CardTitle title="GitHub change workflow" q="Dedicated branch → approved commit → Pull Request → checks / review → merge" />
        <div className="space-y-2 text-xs text-fg2"><div className="mono break-all">{proposal?.branch ?? branch}</div><div>Commit: <span className="mono">{proposal?.commit ?? "Not committed"}</span></div><div>Pull Request: {proposal?.pullRequest ? state : proposal?.prototypeSubmission ? "Change request saved locally — not sent to GitHub" : "Not created"}</div></div>
        <div className="mt-4 flex flex-wrap gap-2">{proposal?.state === "Applying" ? <Button size="sm" loading={busy === "status"} onClick={() => void operation("status")}>Refresh change progress</Button> : proposal?.pullRequest ? <><Button size="sm" variant="secondary" onClick={() => window.open(proposal.pullRequest!, "_blank", "noopener,noreferrer")}>Open Pull Request <ArrowUpRight size={14} /></Button><Button size="sm" variant="tertiary" loading={busy === "status"} onClick={() => void operation("status")}>Refresh review / merge status</Button></> : proposal?.commit && !verified ? <Button size="sm" disabled={!summary.ready || !!busy} onClick={() => setConfirm(true)}>Create pull request</Button> : <Info2>Approval is tied to this exact diff. The default branch is never changed directly.</Info2>}</div>
      </Card>
      <Card><CardTitle title="Re-analysis & verification" q={verified ? `${proposal?.verification?.runId} · historical intervention verified` : "Merge first, then compare matched post-change evidence"} />
        {verified ? <div className="space-y-3"><div className="flex items-center gap-2 text-ok"><ShieldCheck size={18} />{current.file} · {proposal?.verification?.outcome}</div><SrcList list={current.src} /><Info2>{historical ? "The recorded dependency-boundary issue is no longer detected in this snapshot." : "Verification is based on matched post-change evidence, not on approval or application alone."}</Info2></div> : <div className="text-sm text-fg2">{run ? `Post-change analysis: ${run.status}` : merged ? "Re-analysis required before improvement can be verified." : "Waiting for the approved change to be merged through GitHub."}</div>}
        <div className="mt-4 flex flex-wrap gap-2"><Button size="sm" disabled={!isAnalysisIntegrationAvailable || !merged || !proposal?.mergeCommit || verified} title="Analysis APIs are not integrated yet" to={`/app/monitor?run=1&debt=${current.id}`}>Re-analyze</Button><Button size="sm" variant="secondary" disabled={verified || !merged || !proposal?.mergeCommit || run?.commit !== proposal.mergeCommit || run?.status !== "Completed"} loading={busy === "verify"} onClick={() => void operation("verify")}>Verify improvement</Button><Button size="sm" variant="tertiary" to="/app/compare">Before / after comparison</Button></div>
        {verified && comparison && <div className="mt-4 space-y-3 border-t border-line pt-4">
          <Info2>{historical ? `${previous.id} → ${latest.id} · repository comparison; this is not sole attribution to one patch.` : `Matched post-change evidence · ${proposal?.verification?.runId}`}</Info2>
          {comparison.risk && <div className="flex flex-wrap items-center justify-between gap-3 text-sm"><span>Risk</span><span className="flex items-center gap-2"><RiskBadge risk={comparison.risk.before} />→<RiskBadge risk={comparison.risk.after} /></span></div>}
          {(["complexity", "smells", "cycles", "effort"] as const).map((metric) => comparison[metric] && <div key={metric} className="flex items-center justify-between gap-3 text-sm"><span className="capitalize">{metric}</span><Delta from={comparison[metric]!.before} to={comparison[metric]!.after} unit={metric === "effort" ? "h" : ""} /></div>)}
          <div className="text-xs text-ok">Debt item: Verified{current.status === "Resolved" ? " · Resolved" : ""}</div>
        </div>}
      </Card>
    </div>
    <Card><CardTitle title="Evidence & review notes" q={`${latest.id} · supporting context, not a substitute for reviewing code`} right={<Button size="sm" variant="tertiary" onClick={() => setDetails(!details)}>{details ? "Collapse" : "Expand"}</Button>} />
      {details && <div className="space-y-4">
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4"><Stat label="Churn (90d)" value={current.churn} /><Stat label="Bug-fix commits" value={current.bugfix} /><Stat label="Complexity" value={current.cx} /><Stat label="Code smells" value={current.smells} /></div>
        <SrcList list={current.src} /><Info2>{current.cycle ? `Dependency cycle ${current.cycle} extends change impact. Review dependent files and regression tests.` : "Multiple evidence dimensions support the assessment. A single metric does not establish technical debt."}</Info2>
        <SearchBox value={note} onChange={setNote} placeholder="Describe requested changes" />
        <div className="flex flex-wrap gap-2"><Button size="sm" variant="secondary" disabled={proposal?.state !== "Reviewed" || !note.trim()} onClick={() => review(current.id, "Changes requested", { note })}>Request changes</Button><Button size="sm" variant="secondary" disabled={verified || !!busy} onClick={() => void operation("propose")}>Prepare revised proposal</Button><Button size="sm" variant="tertiary" to={`/app/debt/${current.id}`}>Inspect source evidence</Button></div>
        {proposal?.events?.map((event, index) => <div key={index} className="mono text-xs text-fg3">{event.state} · {event.when} · {event.actor ?? "TRACE"}</div>)}
      </div>}
    </Card>
    {confirm && <Dialog title="Create pull request" onClose={() => { if (!busy) { setConfirm(false); setFinalReview(true) } }}>
      <Info2>{prototypeMode ? "Save this change request locally. GitHub is not connected; no remote branch, commit or Pull Request will be created." : "Create a remediation branch, commit only the accepted changes, and open a Pull Request. The default branch is never changed directly."}</Info2>
      <div className="my-5 grid grid-cols-2 gap-4"><Stat label="Repository" value={repository.name} /><Stat label="Files included" value={summary.included} /><Stat label="Additions" value={additions} /><Stat label="Deletions" value={deletions} /></div>
      <div className="mono mb-5 break-all text-xs text-fg2">Source branch: {branch}<br />Base branch: {store.analysis.branch}<br />Revision: {proposal?.revision} · Base commit: {proposal?.baseCommit}</div>
      <fieldset disabled={!!busy} className="mb-5 space-y-3">
        <div><span className="control-label">Pull request title</span><SearchBox showIcon={false} value={prTitle} onChange={setPrTitle} placeholder="Pull request title" /></div>
        <div><span className="control-label">Description</span><SearchBox showIcon={false} value={description} onChange={setDescription} placeholder="Remediation description" /></div>
        <div><span className="control-label">Commit message</span><SearchBox showIcon={false} value={commitMessage} onChange={setCommitMessage} placeholder="Commit message" /></div>
      </fieldset>
      {!prototypeMode && !validated && <Button size="sm" variant="secondary" disabled={!summary.ready || !!busy} loading={busy === "validate"} onClick={() => void validatePatch()}>Validate accepted patch</Button>}
      {!prototypeMode && (!validated || !validation?.canWrite || proposal?.prototypeData) && <Info2>GitHub submission requires validated repository source and confirmed write permissions.</Info2>}
      {error && <ErrorState title="Pull request could not be created" desc={error} actions={<Button disabled={!canSubmit} onClick={() => void createChange()}>Try again</Button>} />}
      <div role="status" className="my-3 text-xs text-fg2">{busy && "Creating pull request…"}</div>
      <div className="flex flex-wrap gap-2"><Button disabled={!canSubmit || !!success} loading={!!busy} onClick={() => void createChange()}><GitPullRequest size={16} />Create pull request</Button><Button variant="secondary" disabled={!!busy} onClick={() => { setConfirm(false); setFinalReview(true); setError("") }}>Back to review</Button></div>
    </Dialog>}
    {finalReview && <Dialog title="Review accepted changes" onClose={() => setFinalReview(false)}>
      <div className="mb-3 text-xs text-fg2">Repository: {repository.owner}/{repository.name} · Base branch: {store.analysis.branch}</div>
      <Info2>{summary.included} files · {summary.accepted} accepted hunks · {summary.rejected} rejected hunks excluded · +{additions} / −{deletions}. Inspect this exact patch before approval.</Info2>
      <div className="my-3 space-y-2 text-xs">{files.map((entry) => {
        const accepted = parseDiff(summary.patch).find((file) => file.path === entry.path)
        return <div key={entry.path} className="mono break-all">{entry.path} · {accepted ? `Included +${accepted.additions} / −${accepted.deletions}` : "Excluded"} · {entry.hunks.filter((hunk) => proposal?.hunkDecisions?.[hunk.id] === "Rejected").length} rejected hunks</div>
      })}</div>
      <div className="my-4 max-h-screen space-y-3 overflow-y-auto">{parseDiff(summary.patch).map((entry) => <CodeDiff key={entry.path} file={entry} originalSource={proposal?.originalSources?.[entry.path]} decisions={Object.fromEntries(entry.hunks.map((hunk) => [hunk.id, "Accepted" as const]))} />)}</div>
      <div className="flex flex-wrap gap-2"><Button variant="secondary" onClick={() => setFinalReview(false)}>Back to review</Button><Button disabled={!summary.ready || !!busy} onClick={() => { review(current.id, "Reviewed"); setFinalReview(false); setConfirm(true); setError("") }}>Continue to GitHub</Button></div>
    </Dialog>}
    {success && <Dialog title={success.url ? "Pull request created" : "Change request ready"} onClose={() => setSuccess(undefined)}>
      <div className="mb-4 flex items-center gap-2 text-ok"><Check size={20} />{success.url ? "Your approved changes are ready for review on GitHub" : "Your approved changes have been saved locally"}</div>
      {!success.url && <Info2>GitHub is not connected. No remote commit or Pull Request was created.</Info2>}
      <div className="my-5 space-y-2 text-sm"><div>Title: {success.title}</div><div>Repository: {repository.owner}/{repository.name}</div><div className="mono">Source branch: {success.branch}<br />Base branch: {success.base}</div>{success.url && <div>Pull request #{new URL(success.url).pathname.split("/").pop()}</div>}</div>
      <div className="flex flex-wrap gap-2"><Button disabled={!success.url} onClick={() => { if (success.url) window.open(success.url, "_blank", "noopener,noreferrer") }}>Open pull request <ArrowUpRight size={14} /></Button><Button variant="secondary" onClick={() => setSuccess(undefined)}>Return to remediation</Button></div>
    </Dialog>}
  </>
}
