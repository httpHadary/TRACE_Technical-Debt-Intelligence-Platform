import type { Proposal } from "./Prototype"
import { summarizeReview } from "./patchReview"

export function validateVerificationMetrics(metrics: NonNullable<Proposal["verification"]>["metrics"]) {
  if (!metrics || !Object.keys(metrics).length)
    throw new Error("Matched before / after metrics are required for verification.")
  const risks = ["Critical", "High", "Medium", "Low", "Resolved"]
  for (const [key, pair] of Object.entries(metrics)) {
    if (!pair || (key === "risk"
      ? !risks.includes(String(pair.before)) || !risks.includes(String(pair.after))
      : !["complexity", "smells", "cycles", "effort"].includes(key) || typeof pair.before !== "number" || typeof pair.after !== "number" || !Number.isFinite(pair.before) || !Number.isFinite(pair.after) || pair.before < 0 || pair.after < 0))
      throw new Error("Verification metrics could not be validated against the analysis result.")
  }
}

export function validatePullRequestUrl(value: string, repository: {
  name: string
  owner: string
}) {
  const url = new URL(value)
  const path = `/${repository.owner}/${repository.name}/pull/`
  if (url.protocol !== "https:" || url.hostname !== "github.com" || url.port || url.username || url.password || !url.pathname.startsWith(path) || !/^[1-9]\d*$/.test(url.pathname.slice(path.length)))
    throw new Error("The Pull Request does not belong to the selected repository.")
}

export function validateGitHubWrite(result: Proposal, source: Proposal, repository: {
  name: string
  owner: string
}, targetBranch: string, action: string) {
  const summary = summarizeReview(source)
  if (!summary.ready || source.approvedDiff !== summary.patch || source.patchValidation?.valid !== true || source.patchValidation.canWrite !== true || !source.patchValidation.validationId || source.patchValidation.patch !== summary.patch || source.patchValidation.baseCommit !== source.baseCommit || !["Approved", "Apply failed", "Applied"].includes(source.state))
    throw new Error("Review every changed file and approve this revision before applying changes.")
  const branch = `techdebt360/${source.debtId.toLowerCase()}`
  const pending = action === "apply" && result.state === "Applying" && !result.commit && !result.pullRequest
  if (result.repository !== repository.name || result.debtId !== source.debtId ||
      result.branch !== branch || result.branch === targetBranch ||
      result.revision !== source.revision || result.diff !== source.approvedDiff ||
      result.baseCommit !== source.baseCommit || (!pending && (!result.commit || result.state !== "Applied")))
    throw new Error("The approved change could not be confirmed on its remediation branch.")
  if (source.commit && action === "pull-request" && result.commit !== source.commit)
    throw new Error("The Pull Request does not match the confirmed remediation commit.")
  if (action === "pull-request" && !result.pullRequest)
    throw new Error("Pull Request creation could not be confirmed. Retry or inspect GitHub.")
  if (result.pullRequest) {
    validatePullRequestUrl(result.pullRequest, repository)
  }
}
