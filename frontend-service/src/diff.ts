export type DiffLine = {
  kind: "added" | "removed" | "context"
  text: string
  before: number | null
  after: number | null
}
export type DiffFile = {
  path: string
  additions: number
  deletions: number
  status: "Added" | "Deleted" | "Modified"
  lines: DiffLine[]
  oldPath: string
  newPath: string
  hunks: DiffHunk[]
}
export type HunkDecision = "Accepted" | "Rejected"
export type DiffHunk = {
  id: string
  beforeStart: number
  beforeCount: number
  afterStart: number
  afterCount: number
  lines: DiffLine[]
  raw: string[]
}

export function parseDiff(diff: string): DiffFile[] {
  const files: DiffFile[] = []
  let file: DiffFile | undefined
  let hunk: DiffHunk | undefined
  let before = 0, after = 0, inHunk = false
  let beforeRemaining = 0, afterRemaining = 0, oldPath = ""
  for (const line of diff.split("\n")) {
    if (line.startsWith("diff --git ")) {
      if (inHunk) return []
      inHunk = false
      file = undefined
      oldPath = ""
    } else if (!inHunk && line.startsWith("--- ")) {
      oldPath = line.slice(4).replace(/^a\//, "")
      file = undefined
    } else if (!inHunk && line.startsWith("+++ ")) {
      if (!oldPath) return []
      const header = line.slice(4).replace(/^b\//, "")
      const path = header === "/dev/null" ? oldPath : header
      if (!path || path.startsWith("/") || path.startsWith('"') || path.split("/").some((part) => !part || part === "." || part === "..")) return []
      file = files.find((item) => item.path === path)
      if (!file) {
        file = { path, oldPath, newPath: header, additions: 0, deletions: 0, lines: [], hunks: [], status: header === "/dev/null" ? "Deleted" : oldPath === "/dev/null" ? "Added" : "Modified" }
        files.push(file)
      }
      inHunk = false
    } else if (line.startsWith("@@")) {
      if (inHunk || !file) return []
      const match = /^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(line)
      if (match) {
        before = Number(match[1]); after = Number(match[3])
        beforeRemaining = Number(match[2] ?? 1); afterRemaining = Number(match[4] ?? 1)
        hunk = { id: `${file.path}:${file.hunks.length}`, beforeStart: before, beforeCount: beforeRemaining, afterStart: after, afterCount: afterRemaining, lines: [], raw: [] }
        file.hunks.push(hunk)
        inHunk = beforeRemaining > 0 || afterRemaining > 0
      } else return []
    } else if (file && inHunk && /^[ +\-]/.test(line)) {
      const kind = line[0] === "+" ? "added" : line[0] === "-" ? "removed" : "context"
      const entry: DiffLine = { kind, text: line.slice(1), before: kind === "added" ? null : before++, after: kind === "removed" ? null : after++ }
      file.lines.push(entry)
      hunk!.lines.push(entry)
      hunk!.raw.push(line)
      if (kind === "added") file.additions++
      if (kind === "removed") file.deletions++
      if (kind !== "added") beforeRemaining--
      if (kind !== "removed") afterRemaining--
      if (beforeRemaining < 0 || afterRemaining < 0) return []
      inHunk = beforeRemaining > 0 || afterRemaining > 0
    } else if (line === "\\ No newline at end of file") {
      if (!hunk) return []
      hunk.raw.push(line)
      continue
    } else if (inHunk || /^[ +\-]/.test(line) || line.startsWith("Binary files ") || line === "GIT binary patch") {
      return []
    }
  }
  return inHunk || files.some((file) => !file.lines.length) ? [] : files
}
