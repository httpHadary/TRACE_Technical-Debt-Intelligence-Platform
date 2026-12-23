import { parseDiff, type DiffFile, type HunkDecision } from "./diff"

export type PatchReview = {
  diff?: string
  hunkDecisions?: Record<string, HunkDecision>
  reviewedFiles?: string[]
  originalSources?: Record<string, string>
}

export function needsOriginalSource(file: DiffFile, sources: Record<string, string> = {}) {
  return file.status !== "Added" && !sources[file.path] &&
    !file.lines.some((line) => line.kind !== "added" && /[\w]/.test(line.text))
}

// Match every old line to the pinned source before displaying a reconstructed version.
export function applyFilePatch(file: DiffFile, original: string, decisions?: Record<string, HunkDecision>) {
  const source = original.replace(/\r\n/g, "\n").split("\n")
  let cursor = 0
  const output: string[] = []
  for (const hunk of file.hunks) {
    const start = hunk.beforeCount === 0 ? hunk.beforeStart : hunk.beforeStart - 1
    if (start < cursor || start > source.length) throw new Error("Patch context does not match the original source.")
    const before = hunk.lines.filter((line) => line.kind !== "added").map((line) => line.text)
    if (before.some((line, index) => source[start + index] !== line))
      throw new Error("Patch context does not match the original source.")
    output.push(...source.slice(cursor, start))
    output.push(...(decisions && decisions[hunk.id] !== "Accepted" ? before : hunk.lines.filter((line) => line.kind !== "removed").map((line) => line.text)))
    cursor = start + hunk.beforeCount
  }
  return [...output, ...source.slice(cursor)].join("\n")
}

export function summarizeReview(proposal: PatchReview) {
  const files = parseDiff(proposal.diff ?? "")
  const decisions = proposal.hunkDecisions ?? {}
  const hunks = files.flatMap((file) => file.hunks)
  const accepted = hunks.filter((hunk) => decisions[hunk.id] === "Accepted").length
  const rejected = hunks.filter((hunk) => decisions[hunk.id] === "Rejected").length
  const pending = hunks.length - accepted - rejected
  const reviewed = files.filter((file) => proposal.reviewedFiles?.includes(file.path) || file.hunks.every((hunk) => !!decisions[hunk.id])).length
  const included = files.filter((file) => file.hunks.some((hunk) => decisions[hunk.id] === "Accepted"))
  const problems: string[] = []
  const sections: string[] = []
  if (!files.length) problems.push("The proposed diff could not be parsed.")
  for (const file of included) {
    if (needsOriginalSource(file, proposal.originalSources)) problems.push(`${file.path}: original source could not be loaded.`)
    if (proposal.originalSources?.[file.path]) {
      try { applyFilePatch(file, proposal.originalSources[file.path]) }
      catch (error) { problems.push(`${file.path}: ${(error as Error).message}`) }
    }
    const selected = file.hunks.filter((hunk) => decisions[hunk.id] === "Accepted")
    if (file.status !== "Modified" && selected.length !== file.hunks.length)
      problems.push(`${file.path}: added or deleted files must be selected as a complete unit.`)
    if (file.status === "Modified" && file.oldPath !== file.newPath)
      problems.push(`${file.path}: renamed files require a complete server-validated patch.`)
    let offset = 0, previousEnd = -1
    const content: string[] = []
    for (const hunk of selected) {
      if (hunk.beforeStart < previousEnd) problems.push(`${file.path}: overlapping change blocks need attention.`)
      previousEnd = hunk.beforeStart + hunk.beforeCount
      const afterStart = hunk.beforeStart + offset + (hunk.beforeCount === 0 ? 1 : 0) - (hunk.afterCount === 0 ? 1 : 0)
      content.push(`@@ -${hunk.beforeStart},${hunk.beforeCount} +${afterStart},${hunk.afterCount} @@`, ...hunk.raw)
      offset += hunk.afterCount - hunk.beforeCount
    }
    sections.push(`--- ${file.oldPath === "/dev/null" ? "/dev/null" : `a/${file.oldPath}`}\n+++ ${file.newPath === "/dev/null" ? "/dev/null" : `b/${file.newPath}`}\n${content.join("\n")}`)
  }
  const patch = sections.join("\n")
  const selectedFiles = parseDiff(patch)
  if (accepted && !selectedFiles.length) problems.push("The accepted patch is not a valid unified diff.")
  return {
    files, accepted, rejected, pending, reviewed, included: included.length, patch, problems,
    additions: selectedFiles.reduce((sum, file) => sum + file.additions, 0),
    deletions: selectedFiles.reduce((sum, file) => sum + file.deletions, 0),
    ready: !!accepted && selectedFiles.some((file) => file.additions + file.deletions > 0) && !pending && reviewed === files.length && !problems.length,
  }
}
