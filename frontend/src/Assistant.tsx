import { useRepositoryData } from "./RepositoryData"
import { useEffect, useRef, useState, useId } from "react"
import { useLocation } from "react-router"
import { Sparkles, Square, Copy, Download, Share2, Trash2, Paperclip, ArrowUp } from "lucide-react"
import {
  Button,
  Card,
  CardTitle,
  PageHeader,
  SearchBox,
  Code,
  Dialog,
  useToast,
  KindTag,
} from "./ui"
import { usePrototype } from "./Prototype"
import { debts } from "./data"
import { hasServiceConnection, requestService } from "./integration"
import { answerRepositoryQuestion } from "./repository"

function AssistantIdentity() {
  const id = useId().replace(/:/g, "")
  return (
    <svg
      viewBox="0 0 160 160"
      className="h-24 w-24 shrink-0"
      role="img"
      aria-label="Glossy engineering robot holding a double open-end wrench"
    >
      <defs>
        <linearGradient id={id} x2=".8" y2="1">
          <stop stopColor="var(--fg)" />
          <stop offset=".35" stopColor="var(--accent)" />
          <stop offset="1" stopColor="var(--accent-strong)" />
        </linearGradient>
      </defs>
      <ellipse cx="78" cy="145" rx="44" ry="8" fill="var(--line)" />
      <rect x="47" y="81" width="63" height="52" rx="18" fill={`url(#${id})`} />
      <rect x="36" y="29" width="85" height="65" rx="24" fill={`url(#${id})`} />
      <rect x="47" y="43" width="62" height="35" rx="13" fill="var(--deep)" />
      <ellipse cx="64" cy="58" rx="6" ry="8" fill="var(--accent)" />
      <ellipse cx="92" cy="58" rx="6" ry="8" fill="var(--accent)" />
      <path
        d="M49 34 Q78 22 107 34"
        fill="none"
        stroke="var(--fg)"
        strokeWidth="3"
        opacity=".7"
      />
      <rect x="57" y="126" width="17" height="17" rx="6" fill={`url(#${id})`} />
      <rect x="88" y="126" width="17" height="17" rx="6" fill={`url(#${id})`} />
      <path
        d="M44 96 L31 112 M113 97 L128 105"
        stroke={`url(#${id})`}
        strokeWidth="16"
        strokeLinecap="round"
      />
      <path
        d="M129 128 L129 73 M129 73 L120 66 L118 56 L126 63 L132 63 L140 56 L138 66 Z M129 128 L120 135 L118 145 L126 138 L132 138 L140 145 L138 135 Z"
        fill="var(--fg2)"
        stroke="var(--fg3)"
        strokeWidth="5"
        strokeLinejoin="round"
      />
      <circle cx="129" cy="105" r="8" fill={`url(#${id})`} />
    </svg>
  )
}

type Message = {
  role: "user" | "assistant"
  text: string
}
export default function Assistant({ panel = false }: { panel?: boolean }) {
  const { debts, snapshots } = useRepositoryData()
  const { store } = usePrototype()
  const location = useLocation()
  const toast = useToast()
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState("")
  const [query, setQuery] = useState("")
  const [thinking, setThinking] = useState(false)
  const [exportState, setExportState] = useState("")
  const [attachmentSelected, setAttachmentSelected] = useState(() => {
    try { return sessionStorage.getItem("td360-attachment-selected") === "true" } catch { return false }
  })
  const controller = useRef<AbortController | null>(null)
  useEffect(() => () => controller.current?.abort(), [])
  const params = new URLSearchParams(location.search)
  const debtId = location.pathname.startsWith("/app/debt/")
    ? location.pathname.split("/").pop()
    : params.get("items")?.split(",")[0]
  const debt = debts.find((item) => item.id === debtId)
  const repository = store.analysis.target
  const context = {
    repository,
    branch: store.analysis.branch,
    snapshot: snapshots[snapshots.length - 1].id,
    debt: debt ?? null,
    architecture: params.get("node") ?? params.get("file"),
    remediation: debt ? (store.proposals[debt.id] ?? null) : null,
    page: location.pathname,
  }
  useEffect(() => {
    controller.current?.abort()
    setThinking(false)
    setMessages([])
    setExportState("")
  }, [location.pathname, location.search, repository])
  const send = async (text: string) => {
    if (!text.trim() || thinking) return
    const conversation = [
      ...messages,
      { role: "user" as const, text: text.trim() },
    ]
    setMessages(conversation)
    setInput("")
    setThinking(true)
    const abort = new AbortController()
    controller.current = abort
    try {
      const result = !hasServiceConnection
        ? answerRepositoryQuestion(text, debt, repository)
        : await requestService<{
            answer: string
            references: string[]
          }>(
            "assistant/messages",
            { messages: conversation, context },
            abort.signal,
          )
      if (
        !result.answer ||
        !Array.isArray(result.references) ||
        !result.references.length
      )
        throw new Error("An evidence-grounded response is unavailable.")
      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          text: `${result.answer}\n\nEvidence references: ${result.references.join(", ")}\nAI interpretation does not override measured assessment.`,
        },
      ])
    } catch (failure) {
      if (!abort.signal.aborted)
        setMessages((previous) => [
          ...previous,
          {
            role: "assistant",
            text: `AI assistance unavailable. ${
              failure instanceof Error ? failure.message : "Retry later."
            }${
              debt
                ? `\n\nAvailable record: ${debt.id}, ${debt.file}, priority ${debt.priority}, risk ${debt.risk}; complexity ${debt.cx}, churn ${debt.churn}, ${debt.bugfix} bug-fix commits. Inspect the source evidence before deciding.`
                : "\n\nSelect a debt item or inspect repository evidence to provide more specific context."
            }\nNo AI recommendation or repository change was produced.`,
          },
        ])
    } finally {
      setThinking(false)
    }
  }
  const transcript = () =>
    messages
      .map((message) => `${message.role.toUpperCase()}\n${message.text}`)
      .join("\n\n")
  const copy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text)
      toast("Copied to clipboard")
    } catch {
      toast("Clipboard unavailable")
    }
  }
  const exportConversation = async () => {
    setExportState("Preparing export")
    try {
      const blob = new Blob(
        [
          `# TRACE Assistant\n${repository} · ${context.branch} · ${context.snapshot}\n\n${transcript()}`,
        ],
        { type: "text/markdown" },
      )
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement("a")
      anchor.href = url
      anchor.download = "trace-conversation.md"
      anchor.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      setExportState("Export ready · Markdown document downloaded")
    } catch {
      setExportState("Export failed")
    }
  }
  const prompts = [
    "Why is this debt item high risk?",
    "Explain the evidence behind this priority",
    "What files are contributing to this hotspot?",
    "Explain this architecture cycle",
    "What remediation would you recommend?",
    "Show me what changed after the last analysis",
    "What should we investigate first?",
  ]
  return (
    <>
      {!panel && (
        <PageHeader
          eyebrow="Evidence-grounded assistance"
          title="AI Assistant"
          desc="Explain evidence, investigate architecture and prepare human-reviewed remediation"
        />
      )}
      <Card level={2}>
        <div className="flex items-center gap-4">
          <AssistantIdentity />
          <div>
            <CardTitle
              title="Your engineering intelligence assistant"
              q="TRACE Assistant"
            />
            <p className="text-sm text-fg2">
              Ask about debt, repository health, evidence, architecture and
              remediation. You stay in control of every change.
            </p>
          </div>
        </div>
      </Card>
      <div className="mono my-4 text-xs text-fg3">
        {repository} · {context.branch} · {context.snapshot}
        {debt ? ` · ${debt.id}` : ""}
      </div>
      <div className="mb-4 flex flex-wrap gap-2">
        {prompts.map((prompt) => (
          <Button
            key={prompt}
            size="sm"
            variant="secondary"
            disabled={thinking}
            onClick={() => send(prompt)}
          >
            {prompt}
          </Button>
        ))}
      </div>
      <SearchBox
        value={query}
        onChange={setQuery}
        placeholder="Search conversation"
      />
      <div aria-live="polite" className="my-4 space-y-3">
        {messages
          .filter((message) =>
            message.text.toLowerCase().includes(query.toLowerCase()),
          )
          .map((message, index) => (
            <Card key={index}>
              <CardTitle
                title={message.role === "user" ? "You" : "Assistant"}
                right={message.role === "assistant" && <KindTag k="ai" />}
              />
              <Code>{message.text}</Code>
              {message.role === "assistant" && (
                <Button
                  size="sm"
                  variant="tertiary"
                  className="mt-2"
                  onClick={() => copy(message.text)}
                >
                  <Copy size={14} />
                  Copy response
                </Button>
              )}
            </Card>
          ))}
        {thinking && (
          <p role="status" className="text-xs text-fg2">
            Requesting an evidence-grounded answer…
          </p>
        )}
      </div>
      <div className="assistant-composer flex min-w-0 items-center gap-2 rounded-2xl border border-line bg-surface2 p-2">
        <Button size="sm" variant="tertiary" className="composer-icon assistant-attachment shrink-0" selected={attachmentSelected} aria-label="Attach files" title="Attach files" onClick={() => {
          const selected = !attachmentSelected
          setAttachmentSelected(selected)
          try { sessionStorage.setItem("td360-attachment-selected", String(selected)) } catch {}
        }}><Paperclip size={18} /></Button>
        <div className="min-w-0 flex-1"><SearchBox value={input} onChange={setInput} showIcon={false} onSubmit={() => void send(input)} placeholder="Ask about the current engineering context" /></div>
        <Button size="sm" className="assistant-send composer-icon shrink-0" disabled={thinking || !input.trim()} loading={thinking} aria-label={thinking ? "Sending message" : "Send message"} title={thinking ? "Sending message" : "Send message"} onClick={() => void send(input)}>{!thinking && <ArrowUp size={18} />}</Button>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {thinking && (
          <Button
            size="sm"
            variant="secondary"
            onClick={() => {
              controller.current?.abort()
              setThinking(false)
            }}
          >
            <Square size={14} />
            Stop generation
          </Button>
        )}
        <Button
          size="sm"
          variant="tertiary"
          disabled={thinking || !messages.length}
          onClick={() => {
            setMessages([])
            setExportState("")
          }}
        >
          <Trash2 size={14} />
          Clear conversation
        </Button>
        <Button
          size="sm"
          variant="tertiary"
          disabled={!messages.length}
          onClick={async () => {
            try {
              if (navigator.share)
                await navigator.share({
                  title: "TRACE conversation",
                  text: transcript(),
                })
              else await copy(transcript())
            } catch {
              toast("Conversation not shared")
            }
          }}
        >
          <Share2 size={14} />
          Share
        </Button>
        <Button
          size="sm"
          variant="tertiary"
          disabled={!messages.length}
          onClick={exportConversation}
        >
          <Download size={14} />
          Export document
        </Button>
      </div>
      {exportState && (
        <p role="status" className="mt-2 text-xs text-fg3">
          {exportState}
        </p>
      )}
    </>
  )
}

export function AssistantEntry() {
  const location = useLocation()
  const [open, setOpen] = useState(false)
  if (
    [
      "/app/architecture",
      "/app/files",
      "/app/remediation",
      "/app/assistant",
      "/app/monitor",
    ].includes(location.pathname)
  )
    return null
  return (
    <>
      <div className="fixed bottom-6 right-6 z-30">
        <Button size="sm" onClick={() => setOpen(true)}>
          <Sparkles size={16} />
          AI Assistant
        </Button>
      </div>
      {open && (
        <Dialog title="AI Assistant" onClose={() => setOpen(false)}>
          <Assistant panel />
        </Dialog>
      )}
    </>
  )
}
