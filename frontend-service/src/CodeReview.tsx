import { useState } from "react"
import { FileCode2, Check } from "lucide-react"
import { Button, Card, CardTitle, Github } from "./ui"
import type { DiffFile } from "./diff"

type Props = {
  files: DiffFile[]
  reviewed: string[]
  explanation: string
  owner: string
  repository: string
  commit: string
  onReview: (path: string) => void
  canReview: boolean
  onApply: () => void
  canApply: boolean
}
export default function CodeReview(props: Props) {
  const [selected, setSelected] = useState(props.files[0]?.path ?? "")
  const file = props.files.find((item) => item.path === selected) ?? props.files[0]
  const additions = props.files.reduce((sum, item) => sum + item.additions, 0)
  const deletions = props.files.reduce((sum, item) => sum + item.deletions, 0)
  return <Card level={3} className="mb-4">
    <CardTitle title="AI proposed code changes" q={`${props.files.length} files changed · review the exact diff before approval`} right={<span className="mono text-sm"><span className="text-ok">+{additions}</span>{" / "}<span className="text-crit">−{deletions}</span></span>} />
    <div className="grid gap-4 lg:grid-cols-4">
      <div className="space-y-2">
        {props.files.map((item) => <Button key={item.path} size="sm" variant="secondary" selected={item.path === file?.path} className="w-full justify-start !whitespace-normal text-left" onClick={() => setSelected(item.path)}>
          <FileCode2 size={16} className="shrink-0" />
          <span className="min-w-0"><span className="mono block break-all">{item.path.split("/").pop()}</span><span className="mono mt-1 block break-all text-xs text-fg3">{item.path}</span><span className="mt-1 block text-xs text-fg3">{item.status} · +{item.additions} / −{item.deletions} · {props.reviewed.includes(item.path) ? "Reviewed" : "Needs review"}</span></span>
          {props.reviewed.includes(item.path) && <Check size={14} className="shrink-0 text-ok" />}
        </Button>)}
      </div>
      <div className="min-w-0 lg:col-span-3">
        {file ? <>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <div><div className="mono break-all text-sm font-semibold">{file.path}</div><div className="mt-1 text-xs text-fg3">Java · {props.commit} · Before / After · unchanged context is neutral</div></div>
            <Button size="sm" variant="secondary" disabled={!props.canReview} onClick={() => props.onReview(file.path)}>{props.reviewed.includes(file.path) ? "Mark unreviewed" : "Mark file reviewed"}</Button>
          </div>
          <div className="code-diff overflow-x-auto rounded-xl border border-line">
            <table className="w-full border-collapse mono text-xs" aria-label={`Code diff for ${file.path}`}>
              <thead><tr className="bg-deep text-fg3"><th className="p-2 text-right font-medium">Before</th><th className="p-2 text-right font-medium">After</th><th className="p-2 text-left font-medium">Code changes</th></tr></thead>
              <tbody>{file.lines.map((line, index) => <tr key={index} className={line.kind === "added" ? "bg-ok/10 text-ok" : line.kind === "removed" ? "bg-crit/10 text-crit" : "bg-deep text-fg2"}>
                <td className="select-none border-r border-line px-3 py-1 text-right text-fg3">{line.before ?? ""}</td><td className="select-none border-r border-line px-3 py-1 text-right text-fg3">{line.after ?? ""}</td>
                <td className="whitespace-pre px-3 py-1"><span aria-label={line.kind === "added" ? "Added" : line.kind === "removed" ? "Removed" : "Context"} className="mr-3 select-none">{line.kind === "added" ? "+" : line.kind === "removed" ? "−" : " "}</span>{line.text || " "}</td>
              </tr>)}</tbody>
            </table>
          </div>
          <div className="mt-4 text-sm leading-relaxed text-fg2">{props.explanation}</div>
          <div className="mt-4 flex flex-wrap gap-3">
            <Button size="sm" variant="secondary" to={`https://github.com/${encodeURIComponent(props.owner)}/${encodeURIComponent(props.repository)}/blob/${encodeURIComponent(props.commit)}/${file.path.split("/").map(encodeURIComponent).join("/")}`}><Github size={15} />Open in GitHub</Button>
            {props.canApply && <Button size="sm" onClick={props.onApply}>Apply Changes</Button>}
          </div>
        </> : <CardTitle title="Prepare a code-change proposal to begin review" q="Affected files and the exact diff will appear here." />}
      </div>
    </div>
  </Card>
}
