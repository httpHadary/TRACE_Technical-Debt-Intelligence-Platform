import { useState } from "react"
import {
  Sun,
  Moon,
  Download,
  Terminal,
  Plus,
  LogOut,
  WifiOff,
  Check,
} from "lucide-react"
import {
  Github,
  Button,
  Card,
  CardTitle,
  PageHeader,
  Code,
  Tabs,
  Empty,
  ErrorState,
  Skeleton,
  RiskBadge,
  StatusBadge,
  AnBadge,
  SrcChip,
  useToast,
  cx,
  Pill,
  Dialog,
  Info2,
} from "../ui"
import { useTheme } from "../Shell"
import { useNavigate } from "react-router"
import {
  Fingerprint,
  FolderGit2,
  Network,
  History,
  ListChecks,
  Flame,
  Search,
  ShieldCheck,
} from "lucide-react"
import { Link } from "react-router"
import { PrototypeNotice } from "../ui"
import { ConnectionState, LogoutAction } from "../PrototypeControls"
import { usePrototype } from "../Prototype"

function Toggle({
  label,
  desc,
  def,
}: {
  label: string
  desc?: string
  def?: boolean
}) {
  const [on, setOn] = useState(() => {
    try {
      const value = sessionStorage.getItem(`td360-pref-${label}`)
      return value === null ? !!def : value === "true"
    } catch {
      return !!def
    }
  })
  const toast = useToast()
  return (
    <div className="flex items-center justify-between gap-4 border-b border-line py-3 last:border-0">
      <div>
        <div className="font-semibold">{label}</div>
        {desc && <div className="text-xs text-fg3">{desc}</div>}
      </div>
      <button
        role="switch"
        aria-checked={on}
        aria-label={label}
        onClick={() => {
          setOn(!on)
          try {
            sessionStorage.setItem(`td360-pref-${label}`, String(!on))
          } catch {}
          toast(
            "Preference saved locally — no integration or automated task is activated",
          )
        }}
        className={cx(
          "relative h-6 w-11 rounded-full transition-colors",
          on ? "bg-[#7043b0]" : "bg-surface3",
        )}
      >
        <span
          className={cx(
            "absolute top-0.5 h-5 w-5 rounded-full bg-white transition-all",
            on ? "left-[22px]" : "left-0.5",
          )}
        />
      </button>
    </div>
  )
}

export function SettingsPage() {
  const { theme, toggle } = useTheme()
  const toast = useToast()
  const { store } = usePrototype()
  const download = () => {
    const url = URL.createObjectURL(
      new Blob(
        [
          JSON.stringify(
            { plans: store.plans, proposals: store.proposals },
            null,
            2,
          ),
        ],
        { type: "application/json" },
      ),
    )
    const link = document.createElement("a")
    link.href = url
    link.download = "trace-workspace.json"
    link.click()
    URL.revokeObjectURL(url)
    toast("Workspace document exported")
  }
  return (
    <>
      <PageHeader
        eyebrow="Account"
        title="Settings"
        actions={<LogoutAction />}
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle title="Profile & GitHub connection" />
          <div className="flex flex-wrap items-center gap-3">
            {store.currentUser?.avatarUrl ? <img src={store.currentUser.avatarUrl} alt="" className="h-12 w-12 rounded-full" /> : <span className="flex h-12 w-12 items-center justify-center rounded-full bg-gradient-to-br from-[#bfa8df] to-[#511b9d] font-bold text-white">{(store.currentUser?.login ?? "GH").slice(0, 2).toUpperCase()}</span>}
            <div className="flex-1">
              <div className="font-semibold">{store.currentUser?.name || store.currentUser?.login || "GitHub user"}</div>
              {store.currentUser?.login && <div className="text-xs text-fg3">@{store.currentUser.login}</div>}
              <div className="flex items-center gap-1.5 text-xs text-fg2">
                <Github size={12} />
                {store.authenticated
                  ? "GitHub connected"
                  : "GitHub connection required"}
              </div>
            </div>
            <Button size="sm" variant="secondary" to="/app/repositories">
              Repositories
            </Button>
          </div>
        </Card>
        <Card>
          <CardTitle title="Theme" q="Light and dark use separate token sets" />
          <div className="flex gap-3">
            {(["dark", "light"] as const).map((t) => (
              <button
                key={t}
                aria-pressed={theme === t}
                onClick={() => theme !== t && toggle()}
                className={cx(
                  "flex flex-1 items-center justify-center gap-2 rounded-xl border py-4 font-semibold",
                  theme === t ? "selection-active" : "border-line",
                )}
              >
                {t === "dark" ? <Moon size={16} /> : <Sun size={16} />}
                {t[0].toUpperCase() + t.slice(1)}
              </button>
            ))}
          </div>
        </Card>
        <Card>
          <CardTitle title="Analysis preferences" />
          <Toggle label="Include SATD by default" />
          <Toggle
            label="Re-analyze on new commits"
            desc="Manual triggers remain available"
          />
          <Toggle label="Keep partial results on failure" def />
        </Card>

        <Card>
          <CardTitle title="Optional AI settings" />
          <Toggle
            label="Enable AI-assisted explanations"
            desc="Explains existing evidence. Never creates evidence"
          />
          <Toggle label="Store AI analysis history" def />
        </Card>
        <Card>
          <CardTitle title="Data & privacy" />
          <p className="mb-3 text-fg2">
            Plans and review states are stored in this browser session. GitHub
            credentials must remain on the secure service.
          </p>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="secondary" onClick={download}>
              <Download size={14} />
              Export local session
            </Button>
            <Button size="sm" variant="danger" disabled>
              Account deletion unavailable
            </Button>
          </div>
        </Card>
        <Card className="lg:col-span-2">
          <CardTitle
            title="Repository records & integrations"
            right={
              <Button size="sm" variant="secondary" to="/app/repositories">
                <Plus size={14} />
                Select repository
              </Button>
            }
          />
          <div className="flex flex-wrap gap-2">
            <SrcChip s="Sonar" />
            <SrcChip s="Git" />
            {[
              "payment-service",
              "order-service",
              "customer-api",
              "analytics-engine",
            ].map((repository) => (
              <Link
                key={repository}
                to={`/app/repositories/${repository}`}
                className="mono rounded-lg border border-line px-3 py-1 text-xs"
              >
                {repository}
              </Link>
            ))}
          </div>
        </Card>
      </div>
    </>
  )
}

export function CliPage() {
  return (
    <>
      <PageHeader
        eyebrow="Developer tool / conceptual CLI guide"
        title="TRACE CLI workflow"
        desc="A conceptual sequence for deployments that provide a CLI. Availability, package names, commands, and sign-in flows depend on deployment."
        actions={
          <Button size="md" variant="secondary" to="/app/repositories">
            Repositories
          </Button>
        }
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle title="Installation" />
          <p className="text-sm text-fg2">
            Use the installer and package name supplied by your TRACE deployment.
          </p>
        </Card>
        <Card>
          <CardTitle title="Authentication & repository" />
          <p className="text-sm text-fg2">
            Follow the authentication and repository connection steps documented
            for your deployment.
          </p>
        </Card>
        <Card className="lg:col-span-2">
          <CardTitle
            title="Analysis commands"
            right={
              <Pill color="var(--accent)" bg="transparent">
                CLI workflow
              </Pill>
            }
          />
          <p className="text-sm text-fg2">
            Analysis inputs and outputs depend on configured services. Review the
            evidence and results returned by your deployment.
          </p>
        </Card>
      </div>
    </>
  )
}

export function PublicCli() {
  return (
    <div className="landing-container min-h-full py-8">
      <Link to="/" className="mb-6 inline-flex text-sm text-accent">
        ← Back to TRACE
      </Link>
      <CliPage />
    </div>
  )
}

export function ProductGuide() {
  return (
    <div className="landing-container min-h-full py-8">
      <Link to="/" className="mb-6 inline-flex text-sm text-accent">
        ← Back to TRACE
      </Link>
      <PageHeader
        eyebrow="Product guide"
        title="TRACE product guide"
        desc="Engineering intelligence built around measured evidence, explainable assessment and human-reviewed action"
      />
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardTitle title="Core evidence workflow" />
          <p className="text-sm leading-7 text-fg2">
            GitHub repository → configuration → Git history and SonarQube
            evidence → architecture analysis → optional SATD → aggregation →
            assessment → risk, impact and effort → prioritized debt →
            remediation → re-analysis → verification → historical comparison
          </p>
        </Card>
        <Card>
          <CardTitle title="What you can explore" />
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="secondary" to="/app/overview">
              Repository overview
            </Button>
            <Button size="sm" variant="secondary" to="/app/outlook">
              Trend-based forecast
            </Button>
            <Button size="sm" variant="secondary" to="/app/remediation">
              Human-reviewed AI workflow
            </Button>
            <Button size="sm" variant="secondary" to="/cli">
              CLI guide
            </Button>
          </div>
        </Card>
        <Card>
          <CardTitle title="Trust boundaries" />
          <ul className="space-y-2 text-sm text-fg2">
            <li>Measured evidence is distinct from computed assessment</li>
            <li>Projected estimates are not certain future outcomes</li>
            <li>
              AI explanations and proposed diffs require human review
              measurements
            </li>
            <li>
              Approval is not application, and application is not verification
            </li>
          </ul>
        </Card>
        <Card>
          <CardTitle title="Project links" />
          <p className="text-sm text-fg2">
            GitHub source repository, contact and research publication links
            have not been provided — no invented external destinations are used
          </p>
          <Button className="mt-4" size="sm" to="/login">
            Continue with GitHub
          </Button>
        </Card>
      </div>
    </div>
  )
}

export function States() {
  const [tab, setTab] = useState("Buttons")
  const navigate = useNavigate()
  return (
    <>
      <PageHeader
        eyebrow="Design system"
        title="Components & states"
        desc="Shared interaction patterns, connection feedback and pipeline states"
        actions={
          <Tabs
            items={[
              "Buttons",
              "Empty",
              "Loading",
              "Errors",
              "Connection",
              "Semantics",
            ]}
            value={tab}
            onChange={setTab}
          />
        }
      />
      {tab === "Connection" && (
        <Card>
          <ConnectionState preview />
          <p className="my-4 text-xs text-fg2">
            Live browser offline events trigger this banner across the
            application — last synchronized state is the fixed illustrative
            snapshot, not a live sync time
          </p>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" to="/app/monitor">
              Preview analysis progress / success
            </Button>
            <Button size="sm" variant="secondary" to="/app/monitor">
              Preview analysis failure
            </Button>
          </div>
        </Card>
      )}
      {tab === "Buttons" && (
        <Card className="space-y-6">
          <div className="flex flex-wrap items-center gap-3">
            <Button size="lg">Primary</Button>
            <Button size="lg" variant="secondary">
              Secondary
            </Button>
            <Button size="lg" selected variant="secondary">
              Selected
            </Button>
            <Button size="lg" disabled>
              Disabled
            </Button>
            <Button size="lg" loading>
              Loading
            </Button>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="tertiary">Tertiary</Button>
            <Button variant="danger">Destructive</Button>
            <button className="iconbtn" aria-label="Search">
              <Search size={16} />
            </button>
            <Button size="sm">Small</Button>
          </div>
          <p className="text-xs text-fg3">
            Hover, pressed and focus states are live. Tab through to see the
            focus ring
          </p>
        </Card>
      )}
      {tab === "Empty" && (
        <div className="grid gap-4 md:grid-cols-2">
          <Empty
            icon={<FolderGit2 size={24} />}
            title="No repositories"
            desc="Connect a GitHub repository to begin"
            cta={<Button size="sm">Connect</Button>}
          />
          <Empty
            icon={<History size={24} />}
            title="No analysis yet"
            desc="Run the first analysis to create a snapshot"
            cta={<Button size="sm">Run analysis</Button>}
          />
          <Empty
            icon={<ListChecks size={24} />}
            title="No debt items"
            desc="Nothing crossed the assessment thresholds in this snapshot"
          />
          <Empty
            icon={<Flame size={24} />}
            title="No hotspots"
            desc="No artifact has overlapping evidence"
          />
          <Empty
            icon={<Network size={24} />}
            title="No architecture cycles"
            desc="No dependency cycles were detected. Nice"
          />
          <Empty
            icon={<Fingerprint size={24} />}
            title="No historical snapshots"
            desc="History appears after the second analysis"
          />
          <Empty
            icon={<Search size={24} />}
            title="No search results"
            desc="Try a file name, module or snapshot ID"
          />
          <Empty
            icon={<ShieldCheck size={24} />}
            title="No remediation items"
            desc="Plan a debt item from the backlog"
          />
        </div>
      )}
      {tab === "Loading" && (
        <div className="grid gap-4 md:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <Card key={i}>
              <Skeleton className="mb-3 h-4 w-1/3" />
              <Skeleton className="mb-2 h-8 w-1/2" />
              <Skeleton className="h-24 w-full" />
            </Card>
          ))}
          <Card className="md:col-span-3">
            <Skeleton className="mb-3 h-5 w-48" />
            <div className="space-y-2">
              {[0, 1, 2, 3].map((i) => (
                <Skeleton key={i} className="h-10 w-full" />
              ))}
            </div>
          </Card>
        </div>
      )}
      {tab === "Errors" && (
        <div className="space-y-3">
          <ErrorState
            title="GitHub connection failed"
            desc="Token was revoked. Reconnect to continue"
            actions={<Button size="sm">Reconnect GitHub</Button>}
          />
          <ErrorState
            title="Repository inaccessible"
            desc="northwind-eng/analytics-engine is no longer visible to your account"
            actions={
              <Button size="sm" variant="secondary">
                Check permissions
              </Button>
            }
          />
          <ErrorState
            title="Branch not found"
            desc="release/2.3 does not exist"
            actions={
              <Button size="sm" variant="secondary">
                Choose branch
              </Button>
            }
          />
          <ErrorState
            tone="med"
            title="SonarQube unavailable"
            desc="Other components completed. Retry SonarQube or continue without it"
            actions={
              <>
                <Button size="sm">Retry</Button>
                <Button size="sm" variant="secondary">
                  Continue without
                </Button>
              </>
            }
          />
          <ErrorState
            tone="med"
            title="Partial analysis"
            desc="Architecture analysis failed. Git and SonarQube results are saved"
            actions={<Button size="sm">Retry Architecture</Button>}
          />
          <ErrorState
            title="Network failure"
            desc="Could not reach the server"
            actions={<Button size="sm">Retry</Button>}
          />
        </div>
      )}
      {tab === "Semantics" && (
        <Card className="space-y-5">
          <div className="flex flex-wrap gap-2">
            {(["Critical", "High", "Medium", "Low", "Resolved"] as const).map(
              (r) => (
                <RiskBadge key={r} risk={r} />
              ),
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            {(["Detected", "Planned", "In Progress", "Resolved"] as const).map(
              (r) => (
                <StatusBadge key={r} s={r} />
              ),
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            {([
              "Queued",
              "Running",
              "Completed",
              "Failed",
              "Partially Completed",
            ] as const).map((r) => (
              <AnBadge key={r} s={r} />
            ))}
          </div>
          <div className="flex flex-wrap gap-2">
            {(["Sonar", "Git", "Arch", "SATD"] as const).map((r) => (
              <SrcChip key={r} s={r} />
            ))}
          </div>
          <Terminal size={0} />
        </Card>
      )}
    </>
  )
}
