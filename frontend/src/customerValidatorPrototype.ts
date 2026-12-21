import { parseDiff } from "./diff"
import type { Proposal } from "./Prototype"

// Prototype change set: CustomerValidator is excluded from the customer-api remediation
// so the review flow uses only the first modified file. Local data, no GitHub write.
export function populateCustomerValidator(proposal: Proposal): Proposal {
  if (proposal.repository !== "customer-api" || proposal.commit) return proposal
  const files = parseDiff(proposal.diff ?? "")
  const target = files.find((file) => file.path.endsWith("/CustomerValidator.java"))
  const listed = proposal.files?.some((name) => name.endsWith("CustomerValidator.java"))
  if (!target && !listed && proposal.prototypeData === "customer-validator-v2") return proposal
  const kept = files.filter((file) => file !== target)
  const diff = target ? kept.map((file) => {
    const header = `--- ${file.oldPath === "/dev/null" ? "/dev/null" : `a/${file.oldPath}`}\n+++ ${file.newPath === "/dev/null" ? "/dev/null" : `b/${file.newPath}`}`
    return `${header}\n${file.hunks.map((hunk) => `@@ -${hunk.beforeStart},${hunk.beforeCount} +${hunk.afterStart},${hunk.afterCount} @@\n${hunk.raw.join("\n")}`).join("\n")}`
  }).join("\n\n") : proposal.diff
  const originalSources = { ...proposal.originalSources }
  if (target) delete originalSources[target.path]
  return {
    ...proposal, diff, prototypeData: "customer-validator-v2",
    files: proposal.files?.filter((name) => !name.endsWith("CustomerValidator.java")),
    originalSources,
    hunkDecisions: target ? Object.fromEntries(Object.entries(proposal.hunkDecisions ?? {}).filter(([id]) => !target.hunks.some((hunk) => hunk.id === id))) : proposal.hunkDecisions,
    reviewedFiles: target ? proposal.reviewedFiles?.filter((path) => path !== target.path) : proposal.reviewedFiles,
    ...(target ? { state: "Suggested" as const, acceptedDiff: undefined, approvedDiff: undefined, patchValidation: undefined, prototypeSubmission: undefined } : {}),
  }
}
