// Same-origin service boundary. Secrets, GitHub App installation tokens, OAuth
// state/PKCE, authorization and repository writes belong on the server.
import type { Proposal, Run } from "./Prototype"
import { parseDiff } from "./diff"
import { validateGitHubWrite, validatePullRequestUrl, validateVerificationMetrics } from "./remediationWorkflow"
import { apiRequest, startGitHubLogin } from "./api/client"

export function validateChangeResponse(
  result: Proposal,
  action: string,
  source: Proposal,
  context: {
    owner: string
    repository: string
    targetBranch: string
    branch: string
    runs: Run[]
  },
) {
  if (result.repository !== context.repository || result.debtId !== source.debtId || !result.id || !Number.isInteger(result.revision) || result.revision < 1 || !result.diff || !parseDiff(result.diff).length || !result.baseCommit || !result.events?.length)
    throw new Error("A traceable change response was not returned. Retry.")
  if (action === "propose" && result.state !== "Suggested")
    throw new Error("New proposals require human review before approval.")
  if (action === "propose" && (result.commit || result.verification || result.revision <= source.revision))
    throw new Error("A new review revision is required before creating a change.")
  if (action !== "propose" && (result.revision !== source.revision || result.diff !== (source.approvedDiff ?? source.acceptedDiff ?? source.diff) || result.baseCommit !== source.baseCommit))
    throw new Error("The proposal changed. Review and approve the new revision before applying.")
  if (["apply", "pull-request"].includes(action) && (!result.commit || result.branch !== context.branch || !context.branch.startsWith("techdebt360/") || context.branch === context.targetBranch))
    throw new Error("The approved remediation-branch change was not confirmed. No success is recorded.")
  if (action === "pull-request" || result.pullRequest) {
    let url: URL
    try { url = new URL(result.pullRequest ?? "") } catch { throw new Error("Pull Request creation was not confirmed. Retry.") }
    const parts = url.pathname.split("/")
    if (url.protocol !== "https:" || url.hostname !== "github.com" || parts[1] !== context.owner || parts[2] !== context.repository || parts[3] !== "pull" || !/^[1-9]\d*$/.test(parts[4] ?? "") || parts.length !== 5)
      throw new Error("Pull Request creation was not confirmed. Retry.")
  }
  if (["apply", "pull-request"].includes(action))
    validateGitHubWrite(result, source, { name: context.repository, owner: context.owner }, context.targetBranch, action)
  if (result.pullRequest)
    validatePullRequestUrl(result.pullRequest, { name: context.repository, owner: context.owner })
  if (action === "verify" && (!result.verification?.runId || !["Verified", "Not improved"].includes(result.state) ||
    source.pullRequestState !== "Merged" ||
    !source.mergeCommit || !context.runs.some(run => run.id === result.verification!.runId && run.id === source.analysisRun && run.status === "Completed" && run.debtId === source.debtId && run.target === context.repository && run.commit === source.mergeCommit)))
    throw new Error("Post-change verification evidence was not returned.")
  if (action === "verify") validateVerificationMetrics(result.verification?.metrics)
}

export async function requestService<T>(
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  if (import.meta.env.VITE_SERVICE_ENABLED === "false") {
    throw new Error(serviceFailure(path))
  }
  try {
    return await apiRequest<T>(`/api/${path}`, {
      method: body === undefined ? "GET" : "POST",
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    })
  } catch (failure) {
    if (failure instanceof DOMException && failure.name === "AbortError") throw failure
    const message = failure instanceof Error ? failure.message : serviceFailure(path)
    throw new Error(message)
  }
}

function serviceFailure(path: string) {
  if (path.startsWith("auth/")) return "GitHub authentication failed. Retry."
  if (path.startsWith("analysis/"))
    return "Live analysis is not configured or the backend is unavailable. Connect the TRACE backend and retry."
  if (path.startsWith("assistant/") || path.endsWith("/generate") || path.endsWith("/propose"))
    return "Live AI assistance is not configured or the backend is unavailable. Connect the TRACE backend and retry."
  if (path.startsWith("remediation/"))
    return "The remediation operation could not be completed. No GitHub change is confirmed. Retry."
  return "Repository could not be accessed. Retry or review permissions."
}

export const hasServiceConnection =
  import.meta.env.VITE_SERVICE_ENABLED !== "false"

export const isAnalysisIntegrationAvailable = false

export function startGitHubSignIn() {
  startGitHubLogin()
}
