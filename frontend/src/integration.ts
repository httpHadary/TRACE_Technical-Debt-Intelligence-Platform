// Same-origin service boundary. Secrets, GitHub App installation tokens, OAuth
// state/PKCE, authorization and repository writes belong on the server.
import type { Proposal, Run } from "./Prototype"
import { parseDiff } from "./diff"
import { validateGitHubWrite, validatePullRequestUrl, validateVerificationMetrics } from "./remediationWorkflow"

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
  if (import.meta.env.VITE_SERVICE_ENABLED !== "true") {
    throw new Error(serviceFailure(path))
  }
  const response = await fetch(`/api/${path}`, {
    method: body === undefined ? "GET" : "POST",
    credentials: "same-origin",
    headers:
      body === undefined
        ? { Accept: "application/json" }
        : { Accept: "application/json", "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  })
  if (
    !response.ok ||
    !response.headers.get("content-type")?.includes("application/json")
  ) {
    if (response.status === 401)
      window.dispatchEvent(new Event("td360:session-expired"))
    throw new Error(
      response.status === 401
        ? "Sign in with GitHub to continue."
        : response.status === 403
          ? "Repository permission required."
          : serviceFailure(path),
    )
  }
  return response.json() as Promise<T>
}

function serviceFailure(path: string) {
  if (path.startsWith("auth/")) return "GitHub authentication failed. Retry."
  if (path.startsWith("analysis/"))
    return "Analysis service unavailable. Retry or review configuration."
  if (path.startsWith("assistant/") || path.endsWith("/generate") || path.endsWith("/propose"))
    return "AI assistance is temporarily unavailable. Retry."
  if (path.startsWith("remediation/"))
    return "The remediation operation could not be completed. No GitHub change is confirmed. Retry."
  return "Repository could not be accessed. Retry or review permissions."
}

export const hasServiceConnection =
  import.meta.env.VITE_SERVICE_ENABLED === "true"

export async function startGitHubSignIn() {
  const { authorizationUrl } = await requestService<{
    authorizationUrl: string
  }>("auth/github/start", { returnTo: "/#/app/repositories" })
  const url = new URL(authorizationUrl)
  if (
    url.protocol !== "https:" ||
    url.hostname !== "github.com" ||
    url.pathname !== "/login/oauth/authorize"
  )
    throw new Error("GitHub authorization is unavailable.")
  window.location.assign(url.href)
}
