import { useState } from "react"
import { Button, Info2, Tabs } from "./ui"
import type { DiffLine, FileChange } from "./codeDiff"
import type { HunkDecision } from "./diff"
import { applyFilePatch, needsOriginalSource } from "./patchReview"

function SourceText({ text }: { text: string }) {
  return <>{text.split(/("(?:\\.|[^"\\])*"|\/\/.*|\b(?:public|private|class|return|if|throw|new|void|boolean|static|final|import|package)\b)/g).map((token, index) =>
    <span key={index} className={token.startsWith('"') ? "text-ok" : token.startsWith("//") ? "text-fg3" : /^(public|private|class|return|if|throw|new|void|boolean|static|final|import|package)$/.test(token) ? "text-accent" : undefined}>{token}</span>
  )}</>
}

function CodeLine({ line, side }: {
  line?: DiffLine
  side: "before" | "after"
}) {
  const number = side === "before" ? line?.before : line?.after
  return <div className={`diff-cell ${line?.kind ?? "context"}`} aria-label={line ? `${line.kind} line ${number ?? ""}: ${line.text}` : "No corresponding line"}>
    <span className="diff-number">{number ?? ""}</span>
    <span className="diff-sign" aria-hidden>{line?.kind === "added" ? "+" : line?.kind === "removed" ? "−" : " "}</span>
    <span className="diff-source"><SourceText text={line?.text ?? " "} /></span>
  </div>
}

function splitRows(lines: DiffLine[]) {
  const rows: {
    before?: DiffLine
    after?: DiffLine
  }[] = []
  for (let i = 0; i < lines.length;) {
    if (lines[i].kind === "context") {
      rows.push({ before: lines[i], after: lines[i] }); i++
      continue
    }
    const removed: DiffLine[] = [], added: DiffLine[] = []
    while (i < lines.length && lines[i].kind === "removed") removed.push(lines[i++])
    while (i < lines.length && lines[i].kind === "added") added.push(lines[i++])
    for (let row = 0; row < Math.max(removed.length, added.length); row++)
      rows.push({ before: removed[row], after: added[row] })
  }
  return rows
}

export default function CodeDiff({ file, decisions = {}, onDecision, canDecide = false, originalSource }: {
  file: FileChange
  decisions?: Record<string, HunkDecision>
  onDecision?: (id: string, decision: HunkDecision) => void
  canDecide?: boolean
  originalSource?: string
}) {
  const [view, setView] = useState("Split")
  const missing = needsOriginalSource(file, originalSource ? { [file.path]: originalSource } : {})
  let fullVersions: ReturnType<typeof splitRows> | undefined
  let sourceError = ""
  if (originalSource) {
    try {
      applyFilePatch(file, originalSource)
      // Keep source versions separate from hunk decisions: this is the AI proposal, not the accepted patch.
      const source = originalSource.replace(/\r\n/g, "\n").split("\n")
      fullVersions = []
      let beforeCursor = 0, afterCursor = 0
      const contextRow = () => {
        const line: DiffLine = { kind: "context", text: source[beforeCursor], before: ++beforeCursor, after: ++afterCursor }
        fullVersions!.push({ before: line, after: line })
      }
      for (const hunk of file.hunks) {
        const start = hunk.beforeCount === 0 ? hunk.beforeStart : hunk.beforeStart - 1
        while (beforeCursor < start) contextRow()
        fullVersions.push(...splitRows(hunk.lines))
        beforeCursor = start + hunk.beforeCount
        afterCursor += hunk.afterCount
      }
      while (beforeCursor < source.length) contextRow()
      if (file.hunks.length === 1 && file.hunks[0].beforeStart === 1 && file.hunks[0].beforeCount === source.length)
        fullVersions = undefined // The hunk already displays the complete original and proposed file.
    } catch (error) { sourceError = (error as Error).message }
  }
  return <div className="overflow-hidden rounded-xl border border-line bg-deep">
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line p-3">
      <div className="mono min-w-0 break-all text-xs">{file.path}<span className="ml-3 text-ok">+{file.additions}</span><span className="ml-2 text-crit">−{file.deletions}</span></div>
      <Tabs items={["Split", "Unified"]} value={view} onChange={setView} />
    </div>
    {sourceError && <div className="p-3"><Info2>Needs attention — {sourceError} Approval is blocked.</Info2></div>}
    {fullVersions && view === "Split" && <div className="diff-scroll max-h-96 mono text-xs leading-6" role="region" tabIndex={0} aria-label={`Full source versions for ${file.path}`}>
      <div className="diff-split">
        <div className="diff-head">Before — Original<span className="block break-all text-xs">{file.path} · Java</span></div>
        <div className="diff-head">After — Proposed<span className="block break-all text-xs">{file.path} · Java</span></div>
        {fullVersions.map((row, index) => <div key={index} className="diff-pair">
          <CodeLine side="before" line={row.before} />
          <CodeLine side="after" line={row.after} />
        </div>)}
      </div>
    </div>}
    {file.hunks.map((hunk, index) => {
      const decision = decisions[hunk.id]
      const status = decision ?? (missing || sourceError ? "Needs attention" : "Pending review")
      return <div key={hunk.id} className={decision === "Rejected" ? "diff-hunk-excluded border-t border-line" : "border-t border-line"}>
        <div className="flex flex-wrap items-center justify-between gap-2 bg-surface2 p-3">
          <div className="text-xs"><span className="font-semibold">Hunk {index + 1}</span><span className={`ml-3 ${decision === "Accepted" ? "text-ok" : decision === "Rejected" ? "text-fg3" : "text-med"}`}>{status}</span>{decision === "Rejected" && <span className="ml-2 text-fg3">Excluded from final patch</span>}</div>
          {onDecision && <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="tertiary" className="hunk-action" selected={decision === "Accepted"} disabled={!canDecide} aria-label={`Accept hunk ${index + 1} in ${file.path}`} onClick={() => onDecision(hunk.id, "Accepted")}>Accept hunk</Button>
            <Button size="sm" variant="tertiary" className="hunk-action" selected={decision === "Rejected"} disabled={!canDecide} aria-label={`Reject hunk ${index + 1} in ${file.path}`} onClick={() => onDecision(hunk.id, "Rejected")}>Reject hunk</Button>
          </div>}
        </div>
        <div className="diff-scroll mono text-xs leading-6" role="region" aria-label={`Hunk ${index + 1} in ${file.path}`} tabIndex={0}>
          {view === "Split" ? <div className="diff-split">
            <div className="diff-head">Before — Original<span className="block break-all text-xs">{file.path} · Java · source excerpt</span></div>
            <div className="diff-head">After — Proposed<span className="block break-all text-xs">{file.path} · Java · source excerpt</span></div>
            {(missing || file.status === "Added") && <div className="diff-pair"><div className="p-3 text-fg3">{missing ? "Original source could not be loaded. Load the pinned source before approving this patch." : "New file — no original version."}</div><div /></div>}
            {splitRows(hunk.lines).map((row, rowIndex) => <div key={rowIndex} className="diff-pair"><CodeLine line={row.before} side="before" /><CodeLine line={row.after} side="after" /></div>)}
          </div> : <div>
            <div className="diff-unified-head"><span>Before — Original</span><span>After — Proposed</span><span className="col-span-2">Java · changed lines and unchanged context</span></div>
            {hunk.lines.map((line, lineIndex) => <div key={lineIndex} className={`diff-unified ${line.kind}`}>
              <span className="diff-number">{line.before ?? ""}</span><span className="diff-number">{line.after ?? ""}</span><span className="diff-sign">{line.kind === "added" ? "+" : line.kind === "removed" ? "−" : " "}</span><span className="diff-source"><SourceText text={line.text} /></span>
            </div>)}
          </div>}
        </div>
      </div>
    })}
    <div className="flex flex-wrap gap-4 border-t border-line p-3 text-xs text-fg3"><span className="text-ok">+ Added code</span><span className="text-crit">− Removed code</span><span>Neutral = unchanged context</span></div>
  </div>
}
