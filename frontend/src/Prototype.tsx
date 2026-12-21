import {
  createContext,
  useContext,
  useState,
  useEffect,
  useRef,
  type ReactNode,
  type Context as ReactContext,
} from "react"
import { hasServiceConnection, requestService } from "./integration"
import { repos } from "./data"
import { getRepositoryWorkspace, analyzeRepositoryEvidence } from "./repository"
import { connectedRepositories, getRepositoryData, repositoryCatalog } from "./catalog"
import RepositoryDataProvider from "./RepositoryData"
import { stagesFor, validateAnalysisStage } from "./analysisPipeline"
import { allFilesReviewed, parseDiff } from "./codeDiff"
import type { Risk } from "./data"
import { summarizeReview } from "./patchReview"
import type { HunkDecision } from "./diff"

export type ReviewState = "Generation failed" | "Suggested" | "Reviewed" | "Changes requested" | "Approved" | "Applying" | "Verification" | "Rejected" | "Apply failed" | "Applied" | "Re-analysis" | "Re-analysis failed" | "Verified" | "Not improved"
export type PlanState = "Not started" | "Planned" | "In progress" | "Ready for verification" | "Verified"
export type Proposal = {
  id: string
  debtId: string
  snapshot: string
  when: string
  state: ReviewState
  revision: number
  note?: string
  recommendation?: string
  diff?: string
  files?: string[]
  repository?: string
  branch?: string
  baseCommit?: string
  commit?: string
  pullRequest?: string
  pullRequestState?: "Open" | "Approved" | "Changes requested" | "Merged" | "Closed"
  mergeCommit?: string
  reviewedFiles?: string[]
  hunkDecisions?: Record<string, HunkDecision>
  selectionVersion?: number
  originalSources?: Record<string, string>
  acceptedDiff?: string
  approvedDiff?: string
  prototypeData?: "customer-validator-v2"
  prototypeSubmission?: { patch: string; when: string }
  patchValidation?: {
    patch: string
    baseCommit: string
    valid: boolean
    canWrite: boolean
    validationId: string
  }
  analysisRun?: string
  verification?: {
    runId: string
    when: string
    outcome: "Improved" | "Not improved"
    metrics?: {
      risk?: {
        before: Risk
        after: Risk
      }
      complexity?: {
        before: number
        after: number
      }
      smells?: {
        before: number
        after: number
      }
      cycles?: {
        before: number
        after: number
      }
      effort?: {
        before: number
        after: number
      }
    }
  }
  events?: {
    state: ReviewState
    when: string
    actor?: string
  }[]
}
export type Run = {
  id: string
  when: string
  target: string
  branch: string
  scope: string
  status: string
  completed: number
  total: number
  stage?: string
  error?: string
  snapshot?: string
  debtId?: string
  commit?: string
  satd?: boolean
  summary?: {
    debt: number
    high: number
    effort: number
    cycles: number
  }
}
type Store = {
  authenticated: boolean
  user: string | null
  repositories: typeof repos
  repositoryError: string
  workspaces: Record<string, Pick<Store, "runs" | "proposalHistory" | "plans" | "proposals" | "analysis" | "latestRun">>
  removed: string[]
  runs: Run[]
  proposalHistory: Proposal[]
  plans: Record<string, PlanState>
  proposals: Record<string, Proposal>
  analysis: {
    satd: boolean
    branch: string
    scope: string
    period: string
    target: string
  }
  latestRun: string | null
}
const initial: Store = {
  authenticated: false,
  user: null,
  repositories: hasServiceConnection ? [] : connectedRepositories,
  repositoryError: "",
  workspaces: {},
  removed: [],
  runs: [],
  proposalHistory: [],
  plans: {},
  proposals: {},
  analysis: {
    satd: true,
    branch: "main",
    scope: "Entire repository",
    period: "Last 12 months",
    target: "",
  },
  latestRun: null,
}
type ContextValue = {
  store: Store
  update: (change: Partial<Store>) => void
  plan: (ids: string[], state: PlanState) => void
  review: (id: string, state: ReviewState, extra?: Partial<Proposal>) => void
  logout: () => void
  checkingSession: boolean
  refreshRepositories: () => Promise<void>
  selectRepository: (name: string) => void
  startAnalysis: (debtId?: string) => Promise<void>
  reviewFile: (id: string, path: string) => void
  decideHunks: (id: string, hunkIds: string[], decision: HunkDecision) => void
}
// Keep one context instance across hot reloads so the mounted provider stays valid
const Context: ReactContext<ContextValue | null> = ((globalThis as {
  __td360Prototype?: ReactContext<ContextValue | null>
}).__td360Prototype ??= createContext<ContextValue | null>(null))
export function PrototypeProvider({ children }: { children: ReactNode }) {
  const [store, setStore] = useState<Store>(() => {
    try {
      const saved = JSON.parse(
        sessionStorage.getItem("td360-workspace-v3") ?? "null",
      )
      if (!saved) return initial
      const name = repositoryCatalog[saved.analysis?.target] ? saved.analysis.target : connectedRepositories[0].name
      const seed = getRepositoryWorkspace(name)
      return {
        ...initial, ...saved,
        ...(!hasServiceConnection && saved.authenticated === true ? {
          ...seed,
          runs: saved.runs?.filter((run: Run) => run.target === name).length ? saved.runs.filter((run: Run) => run.target === name) : seed.runs,
          proposals: { ...seed.proposals, ...Object.fromEntries(Object.entries(saved.proposals ?? {}).filter(([, proposal]) => (proposal as Proposal).repository === name)) },
          plans: { ...seed.plans, ...Object.fromEntries(Object.entries(saved.plans ?? {}).filter(([id]) => seed.proposals[id])) },
          analysis: { ...seed.analysis, ...saved.analysis, target: name },
          latestRun: saved.latestRun ?? seed.latestRun,
        } : {}),
        repositories: initial.repositories, repositoryError: "",
        user: !hasServiceConnection && saved.authenticated === true ? "Maryam Hendawyyy" : null,
        authenticated: !hasServiceConnection && saved.authenticated === true,
      }
    } catch {
      return initial
    }
  })
  const running = useRef(new Map<string, AbortController>())
  const [checkingSession, setCheckingSession] = useState(hasServiceConnection)
  const job = useRef<AbortController | null>(null)
  const currentStore = useRef(store)
  currentStore.current = store
  const save = (change: (previous: Store) => Store) =>
    setStore((previous) => {
      const next = change(previous)
      try {
        sessionStorage.setItem("td360-workspace-v3", JSON.stringify(next))
      } catch {}
      return next
    })
  const update = (change: Partial<Store>) =>
    save((previous) => {
      const nextTarget = change.analysis?.target ?? previous.analysis.target
      if (
        change.runs?.some((run) => run.target !== nextTarget) ||
        (change.proposals &&
          Object.values(change.proposals).some(
            (proposal) =>
              proposal.repository && proposal.repository !== nextTarget,
          ))
      )
        return previous
      const target = change.analysis?.target
      if (target !== undefined && target !== previous.analysis.target) {
        const { runs, proposalHistory, plans, proposals, analysis, latestRun } =
          previous
        const workspaces = {
          ...previous.workspaces,
          [analysis.target]: {
            runs,
            proposalHistory,
            plans,
            proposals,
            analysis,
            latestRun,
          },
        }
        const workspace = workspaces[target] ?? (hasServiceConnection ? {
          runs: [], proposalHistory: [], plans: {}, proposals: {},
          analysis: { ...initial.analysis, target, branch: change.analysis!.branch }, latestRun: null,
        } : getRepositoryWorkspace(target))
        return { ...previous, ...workspace, ...change, workspaces }
      }
      return {
        ...previous,
        ...change,
        ...(!hasServiceConnection && change.authenticated === true ? {
          ...getRepositoryWorkspace(previous.analysis.target || connectedRepositories[0].name),
          ...(previous.analysis.target ? {
            runs: previous.runs.length ? previous.runs : getRepositoryWorkspace(previous.analysis.target).runs,
            proposals: { ...getRepositoryWorkspace(previous.analysis.target).proposals, ...previous.proposals },
            plans: { ...getRepositoryWorkspace(previous.analysis.target).plans, ...previous.plans },
            latestRun: previous.latestRun ?? getRepositoryWorkspace(previous.analysis.target).latestRun,
          } : {}),
        } : {}),
        analysis:
          change.authenticated === true &&
          !previous.analysis.target &&
          previous.repositories[0]
            ? {
                ...initial.analysis,
                target: previous.repositories[0].name,
                branch: previous.repositories[0].branch,
              }
            : (change.analysis ?? previous.analysis),
        latestRun: change.latestRun !== undefined ? change.latestRun
          : change.analysis && JSON.stringify(change.analysis) !== JSON.stringify(previous.analysis) ? null
          : change.authenticated === true && !hasServiceConnection ? previous.latestRun ?? getRepositoryData(previous.analysis.target).repository.snapshot
          : previous.latestRun,
        user:
          change.authenticated === true
            ? (previous.user ?? "Maryam Hendawyyy")
            : change.authenticated === false
              ? null
              : previous.user,
      }
    })
  const refreshRepositories = async () => {
    if (!hasServiceConnection) {
      update({ repositories: connectedRepositories, repositoryError: "" })
      return
    }
    try {
      const repositories = await requestService<typeof repos>("repositories")
      if (
        !Array.isArray(repositories) ||
        repositories.some((item) => !item.name || !item.owner || !item.branch)
      )
        throw new Error("Repository list could not be accessed. Retry.")
      const previous = currentStore.current
      if (!previous.authenticated) return
      update({
        repositories,
        repositoryError: "",
        ...(!repositories.some((item) => item.name === previous.analysis.target) ? {
          analysis: {
            ...initial.analysis,
            target: repositories[0]?.name ?? "",
            branch: repositories[0]?.branch ?? "main",
          },
        } : {}),
      })
    } catch (failure) {
      update({
        repositories: [],
        repositoryError:
          failure instanceof Error
            ? failure.message
            : "Repository list could not be accessed. Retry.",
      })
    }
  }
  useEffect(() => {
    if (!hasServiceConnection && store.authenticated && store.repositories.length !== connectedRepositories.length)
      update({ repositories: connectedRepositories })
  }, [store.authenticated, store.repositories])
  useEffect(() => {
    if (!store.authenticated) return
    const run = store.runs.find((item) => item.id === store.latestRun)
    if (run && ["Queued", "Running"].includes(run.status) && !running.current.has(run.target)) {
      if (hasServiceConnection) void startAnalysis(run.debtId)
      else update({ runs: store.runs.map((item) => item.id === run.id ? { ...item, status: "Failed", error: "Analysis was interrupted. Retry to complete the pipeline." } : item) })
    }
  }, [store.authenticated, store.latestRun])
  useEffect(() => {
    const expire = () => {
      job.current?.abort()
      job.current = null
      try {
        sessionStorage.removeItem("td360-workspace-v3")
      } catch {}
      running.current.forEach((controller) => controller.abort())
      running.current.clear()
      setStore(initial)
    }
    window.addEventListener("td360:session-expired", expire)
    return () => {
      window.removeEventListener("td360:session-expired", expire)
      running.current.forEach((controller) => controller.abort())
      running.current.clear()
    }
  }, [])
  useEffect(() => {
    if (!hasServiceConnection) return
    const controller = new AbortController()
    requestService<{ authenticated: boolean }>(
      "auth/session",
      undefined,
      controller.signal,
    )
      .then(async (session) => {
        if (!controller.signal.aborted) {
          update({ authenticated: session.authenticated === true })
          if (session.authenticated) await refreshRepositories()
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) update({ authenticated: false })
      })
      .finally(() => {
        if (!controller.signal.aborted) setCheckingSession(false)
      })
    return () => controller.abort()
  }, [])
  const recordRun = (name: string, run: Run) => save((previous) => {
    if (!previous.authenticated) return previous
    const apply = (workspace: Pick<Store, "runs" | "latestRun" | "proposals">) => ({
      ...workspace, latestRun: run.id,
      runs: [run, ...workspace.runs.filter((item) => item.id !== run.id)],
      proposals: run.debtId && workspace.proposals[run.debtId] ? {
        ...workspace.proposals, [run.debtId]: { ...workspace.proposals[run.debtId], analysisRun: run.id },
      } : workspace.proposals,
    })
    if (previous.analysis.target === name) return { ...previous, ...apply(previous) }
    const workspace = previous.workspaces[name] ?? getRepositoryWorkspace(name)
    return { ...previous, workspaces: { ...previous.workspaces, [name]: { ...workspace, ...apply(workspace) } } }
  })
  const startAnalysis = async (debtId?: string) => {
    const configuration = store.analysis
    const name = configuration.target
    if (!store.authenticated || !name || running.current.has(name)) return
    const proposal = debtId ? store.proposals[debtId] : undefined
    if (debtId && (!proposal || proposal.repository !== name || proposal.pullRequestState !== "Merged" || !proposal.mergeCommit)) return
    const controller = new AbortController()
    running.current.set(name, controller)
    const stages = stagesFor(configuration.satd)
    const existing = store.runs.find((item) => item.id === store.latestRun)
    const resume = hasServiceConnection && existing && ["Queued", "Running"].includes(existing.status) ? existing : undefined
    let run: Run = resume ?? { id: `RUN-${name}-${Date.now()}`, when: new Date().toISOString(), target: name,
      branch: configuration.branch, scope: configuration.scope, status: "Queued", completed: 0,
      total: stages.length, stage: stages[0].name, snapshot: getRepositoryData(name).repository.snapshot, debtId, satd: configuration.satd }
    const publish = (result: Run) => { if (!controller.signal.aborted) recordRun(name, result) }
    publish(run)
    const wait = (ms: number) => new Promise<void>((resolve, reject) => {
      const cancel = () => { clearTimeout(timer); reject(new DOMException("Aborted", "AbortError")) }
      const timer = setTimeout(() => { controller.signal.removeEventListener("abort", cancel); resolve() }, ms)
      controller.signal.addEventListener("abort", cancel, { once: true })
      if (controller.signal.aborted) cancel()
    })
    try {
      if (hasServiceConnection) {
        const validate = (result: Run) => {
          if (!result.id || result.target !== name || result.branch !== configuration.branch || !["Queued", "Running", "Completed", "Failed"].includes(result.status) || !Number.isFinite(result.completed) || !Number.isFinite(result.total) || result.total <= 0 || result.completed < 0 || result.completed > result.total || (result.status === "Completed" && result.completed !== result.total))
            throw new Error("Analysis returned an invalid progress result. Retry.")
          if (debtId && (result.debtId !== debtId || result.commit !== proposal?.mergeCommit))
            throw new Error("Post-merge analysis did not match the remediation evidence.")
          if (result.status === "Completed" && (!result.snapshot || !result.summary || Object.values(result.summary).some((value) => !Number.isFinite(value) || value < 0)))
            throw new Error("Completed analysis did not return a traceable assessment.")
          return result
        }
        run = validate(resume
          ? await requestService<Run>(`analysis/runs/${encodeURIComponent(resume.id)}`, undefined, controller.signal)
          : await requestService<Run>("analysis/runs", { repository: name, configuration, debtId, commit: debtId ? store.proposals[debtId]?.mergeCommit ?? store.proposals[debtId]?.commit : undefined }, controller.signal))
        publish({ ...run, debtId, satd: configuration.satd })
        while (["Queued", "Running"].includes(run.status)) {
          await wait(1000)
          run = validate(await requestService<Run>(`analysis/runs/${encodeURIComponent(run.id)}`, undefined, controller.signal))
          publish({ ...run, debtId, satd: configuration.satd })
        }
      } else {
        for (let i = 0; i < stages.length; i++) {
          if (controller.signal.aborted) return
          run = { ...run, status: "Running", stage: stages[i].name, completed: i }
          publish(run)
          validateAnalysisStage(name, configuration.branch, stages[i].name)
          await wait(450)
          publish({ ...run, completed: i + 1 })
        }
        const result = analyzeRepositoryEvidence(configuration)
        publish({ ...run, summary: result.summary, completed: stages.length, status: "Completed", stage: "Analysis completed" })
      }
    } catch (failure) {
      if (!controller.signal.aborted) recordRun(name, { ...run, status: "Failed", error: failure instanceof Error ? failure.message : "Analysis could not be completed. Retry." })
    } finally {
      if (running.current.get(name) === controller) running.current.delete(name)
    }
  }
  const plan = (ids: string[], state: PlanState) =>
    save((previous) => ({
      ...previous,
      plans: {
        ...previous.plans,
        ...Object.fromEntries(
          ids.filter((id) => getRepositoryData(previous.analysis.target).debts.some((debt) => debt.id === id)).map((id) => [
            id,
            previous.plans[id] === "Verified" ? "Verified" : state,
          ]),
        ),
      },
    }))
  const review = (
    id: string,
    state: ReviewState,
    extra: Partial<Proposal> = {},
  ) =>
    save((previous) => {
      const proposal = previous.proposals[id]
      const summary = proposal ? summarizeReview(proposal) : undefined
      const allowed: Record<ReviewState, ReviewState[]> = {
        "Generation failed": [],
        Suggested: ["Reviewed", "Rejected"],
        Reviewed: ["Approved", "Rejected", "Changes requested"],
        "Changes requested": [],
        Approved: ["Rejected", "Suggested"],
        Applying: [],
        Verification: [],
        "Apply failed": ["Approved"],
        Rejected: [],
        Applied: [],
        "Re-analysis": [],
        "Re-analysis failed": [],
        Verified: [],
        "Not improved": [],
      }
      return proposal && allowed[proposal.state].includes(state) &&
        (!["Reviewed", "Approved"].includes(state) || summary?.ready) &&
        (state !== "Approved" || (!hasServiceConnection && proposal.prototypeData === "customer-validator-v2") || (proposal.patchValidation?.valid && proposal.patchValidation.canWrite && proposal.patchValidation.patch === summary?.patch && proposal.patchValidation.baseCommit === proposal.baseCommit))
        ? {
            ...previous,
            proposals: {
              ...previous.proposals,
              [id]: {
                ...proposal,
                note: extra.note ?? proposal.note,
                state,
                ...(["Reviewed", "Approved"].includes(state) ? { acceptedDiff: summary!.patch } : {}),
                ...(state === "Approved" ? { approvedDiff: summary!.patch } : {}),
                events: [
                  ...(proposal.events ?? [
                    { state: proposal.state, when: proposal.when },
                  ]),
                  {
                    state,
                    when: new Date().toISOString(),
                    actor: previous.user ?? "Reviewer",
                  },
                ],
              },
            },
          }
        : previous
    })
  return (
    <Context.Provider
      value={{
        store,
        update,
        plan,
        review,
        checkingSession,
        refreshRepositories,
        startAnalysis,
        decideHunks: (id, hunkIds, decision) => save((previous) => {
          const proposal = previous.proposals[id]
          if (!proposal || proposal.commit || !["Suggested", "Reviewed", "Approved", "Apply failed"].includes(proposal.state)) return previous
          const validIds = new Set(parseDiff(proposal.diff ?? "").flatMap((file) => file.hunks.map((hunk) => hunk.id)))
          if (!hunkIds.length || hunkIds.some((hunk) => !validIds.has(hunk))) return previous
          const next: Proposal = {
            ...proposal, state: "Suggested", acceptedDiff: undefined, approvedDiff: undefined, patchValidation: undefined, prototypeSubmission: undefined,
            selectionVersion: (proposal.selectionVersion ?? 0) + 1,
            hunkDecisions: { ...proposal.hunkDecisions, ...Object.fromEntries(hunkIds.map((hunk) => [hunk, decision])) },
          }
          next.acceptedDiff = summarizeReview(next).patch
          return { ...previous, proposals: { ...previous.proposals, [id]: next } }
        }),
        reviewFile: (id, path) => save((previous) => {
          const proposal = previous.proposals[id]
          if (!proposal || !["Suggested", "Reviewed"].includes(proposal.state) || !parseDiff(proposal.diff ?? "").some((file) => file.path === path)) return previous
          return { ...previous, proposals: { ...previous.proposals, [id]: { ...proposal, reviewedFiles: [...new Set([...(proposal.reviewedFiles ?? []), path])] } } }
        }),
        selectRepository: (name) => {
          if (name === store.analysis.target) return
          const repository = store.repositories.find(
            (item) => item.name === name && !store.removed.includes(name),
          )
          if (repository)
            job.current?.abort()
          job.current = null
          if (repository)
            update({
              analysis: store.workspaces[name]?.analysis ?? {
                ...initial.analysis, target: name, branch: repository.branch,
              },
            })
        },
        logout: () => {
          job.current?.abort()
          job.current = null
          try {
            sessionStorage.removeItem("td360-workspace-v3")
          } catch {}
          running.current.forEach((controller) => controller.abort())
          running.current.clear()
          setStore(initial)
        },
      }}
    >
      <RepositoryDataProvider name={store.analysis.target} plans={store.plans}>{children}</RepositoryDataProvider>
    </Context.Provider>
  )
}
export const usePrototype = () => {
  const context = useContext(Context)
  if (!context) throw new Error("PrototypeProvider is required")
  return context
}
