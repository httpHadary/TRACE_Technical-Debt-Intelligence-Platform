import { useEffect, useId, useRef, useState } from "react"
import { Link, useNavigate } from "react-router"
import {
  Terminal,
  ShieldCheck,
  Check,
  ArrowRight,
  Loader2,
  XCircle,
  GitBranch,
  Lock,
  Eye,
  Sun,
  Moon,
  ArrowLeft,
} from "lucide-react"
import {
  Github,
  Button,
  Card,
  SrcChip,
  RiskBadge,
  Delta,
  Priority,
  Level,
  Code,
  cx,
  ErrorState,
  Dialog,
  Info2,
} from "../ui"
import { Hero, heroStages } from "../Hero"
import HeroBridge, { RefineryFrame } from "../HeroBridge"
import { ArchGraph, LineChart } from "../viz"
import { trend, debts, Src } from "../data"
import { useTheme } from "../Shell"
import { ArchitecturePreview } from "../ArchitectureScene"
import { usePrototype } from "../Prototype"
import { PrototypeNotice } from "../ui"
import { startGitHubSignIn } from "../integration"

export function Logo({ size = 28, compact = false }: {
  size?: number
  compact?: boolean
}) {
  const gradientId = useId().replace(/:/g, "")
  return (
    <span className="inline-flex items-center gap-2.5">
      <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden>
        <defs>
          <linearGradient id={gradientId} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#DED1F2" />
            <stop offset=".25" stopColor="#BFA8DF" />
            <stop offset=".5" stopColor="#906CC3" />
            <stop offset="1" stopColor="#511B9D" />
          </linearGradient>
        </defs>
        <rect width="32" height="32" rx="9" fill={`url(#${gradientId})`} />
        <path
          d="M8 10h16M8 16h10M8 22h14"
          stroke="#18082f"
          strokeWidth="2.4"
          strokeLinecap="round"
        />
        <circle cx="24" cy="16" r="3" fill="#18082f" />
      </svg>
      {!compact && (
        <span className="text-[17px] font-extrabold tracking-tight">TRACE</span>
      )}
    </span>
  )
}

function Section({
  id,
  eyebrow,
  title,
  desc,
  children,
}: {
  id?: string
  eyebrow: string
  title: string
  desc?: string
  children: React.ReactNode
}) {
  return (
    <section id={id} className="landing-container w-full py-20">
      <div className="mb-10 max-w-2xl">
        <div className="eyebrow mb-3">{eyebrow}</div>
        <h2 className="text-3xl font-extrabold leading-tight tracking-tight md:text-4xl">
          {title}
        </h2>
        {desc && <p className="mt-3 text-base text-fg2">{desc}</p>}
      </div>
      {children}
    </section>
  )
}

export function Landing() {
  const { theme, toggle } = useTheme()
  const { store, checkingSession } = usePrototype()
  const navigate = useNavigate()

  useEffect(() => {
    if (!checkingSession && store.authenticated) {
      navigate("/app/repositories", { replace: true })
    }
  }, [checkingSession, store.authenticated, navigate])

  const [stage, setStage] = useState<number | undefined>()
  const [information, setInformation] = useState<string | null>(null)
  const flow = [
    "Observation",
    "Evidence",
    "Debt candidate",
    "Assessment",
    "Risk · Impact · Effort",
    "Priority",
    "Action",
    "Re-analysis",
    "Verification",
  ]
  return (
    <div className="min-h-full bg-bg">
      <nav className="sticky top-0 z-40 border-b border-line bg-bg/80 backdrop-blur">
        <div className="landing-container flex h-16 items-center justify-between gap-4">
          <Logo />
          <div className="hidden items-center gap-8 text-sm text-fg2 md:flex">
            <a href="#how" className="hover:text-fg">
              How it works
            </a>
            <a href="#arch" className="hover:text-fg">
              Architecture
            </a>
            <a href="#evolution" className="hover:text-fg">
              Evolution
            </a>
            <Link to="/cli" className="hover:text-fg">
              CLI Tool
            </Link>
          </div>
          <div className="flex items-center gap-2">
            <button
              className="iconbtn"
              aria-label="Toggle theme"
              onClick={toggle}
            >
              {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            </button>
            <Button size="sm" to="/login">
              Login
            </Button>
          </div>
        </div>
      </nav>

      {/* hero */}
      <header className="dotgrid relative overflow-hidden border-b border-line">
        <div className="pointer-events-none absolute -top-40 left-1/2 h-[520px] w-[900px] -translate-x-1/2 rounded-full bg-[#511b9d]/25 blur-3xl" />
        <div className="landing-container relative grid items-center gap-10 pb-16 pt-14 lg:grid-cols-2 lg:gap-10 lg:pt-16">
          <div>
            <p className="eyebrow mb-4">Every problem leaves a trace.</p>
            <h1 className="max-w-xl text-[40px] font-extrabold leading-[1.04] tracking-tight md:text-[56px] xl:text-[64px]">
              Technical debt
              <br />
              <span className="brand-gradient-text">
                from scattered signals
              </span>
              <br />
              to explainable decisions
            </h1>
            <p className="mt-6 text-base text-fg2 md:text-[17px]">
              Software systems leave traces of every engineering decision.
              TRACE brings repository history, code analysis, and architecture
              signals into an evidence-led view of technical debt for software
              developers, architects, and engineering leads.
            </p>
            <p className="mt-3 text-sm font-semibold text-accent">
              Detect. Predict. Prioritize. Remediate.
            </p>
            <p className="mt-2 text-sm text-fg3">
              Make technical debt visible, measurable, predictable, and
              actionable.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Button size="lg" to="/login">
                <Github size={20} />
                Continue with GitHub
              </Button>
              <Button size="lg" variant="secondary" to="/app/overview">
                <ArrowRight size={18} />
                See how it works
              </Button>
            </div>
          </div>
          <div id="refinery-hero">
            <HeroBridge stage={stage} />
            {stage !== undefined && (
              <Button
                variant="secondary"
                size="sm"
                className="mt-3"
                onClick={() => setStage(undefined)}
              >
                Resume analysis sequence
              </Button>
            )}
          </div>
        </div>
      </header>

      <Section
        eyebrow="01 · The problem"
        title="A single metric is never technical debt"
        desc="Churn alone is just activity. Complexity alone may be fine. A static-analysis issue is a symptom, not a verdict. Teams drown in signals and still cannot answer what to fix first"
      >
        <div className="grid gap-4 md:grid-cols-3">
          {[
            [
              "Scattered",
              "Evidence lives in Git, SonarQube dashboards and engineers' heads. Nobody can trace a priority back to its cause",
            ],
            [
              "Unranked",
              "Hundreds of findings with no shared notion of risk, impact or remediation effort",
            ],
            [
              "Unverified",
              "After a refactor, nobody re-checks whether the debt actually disappeared",
            ],
          ].map(([t, d], i) => (
            <Card key={t} className="relative overflow-hidden">
              <div className="mono mb-8 text-5xl font-semibold text-surface3">
                0{i + 1}
              </div>
              <h3 className="mb-1 text-lg font-bold">{t}</h3>
              <p className="text-fg2">{d}</p>
            </Card>
          ))}
        </div>
      </Section>

      <Section
        id="how"
        eyebrow="02 · How it works"
        title="From observation to verification, every step visible"
        desc="Every priority in TRACE can be traced back through assessment and evidence to its original source"
      >
        <div className="s2 overflow-x-auto p-6">
          <ol className="flex min-w-[900px] items-center gap-2">
            {flow.map((f, i) => (
              <li key={f} className="flex flex-1 items-center gap-2">
                <div
                  className={cx(
                    "flex-1 rounded-xl border px-3 py-3 text-center text-xs font-semibold",
                    i === 5
                      ? "border-[#bfa8df] bg-[#511b9d] text-white"
                      : "border-line bg-deep text-fg2",
                  )}
                >
                  <span className="mono mb-1 block text-[10px] text-fg3">
                    {String(i + 1).padStart(2, "0")}
                  </span>
                  {f}
                </div>
                {i < flow.length - 1 && (
                  <ArrowRight size={14} className="shrink-0 text-fg3" />
                )}
              </li>
            ))}
          </ol>
        </div>
      </Section>

      <Section
        id="evidence"
        eyebrow="03 · Evidence aggregation"
        title="Four evidence dimensions, one assessment"
        desc="Evidence is normalized per artifact. A debt candidate emerges only when evidence and context agree"
      >
        <div className="grid items-center gap-6 lg:grid-cols-[1fr_auto_1fr]">
          <div className="grid gap-3">
            {([
              ["Git", "Churn 86 · Bug-fix 14 · Co-change 71%"],
              ["Sonar", "Complexity 24 · Smells 8 · Dup 6.4%"],
              ["Arch", "Cycle CY-01 · fan-in 9"],
              ["SATD", "FIXME in AuthService:142"],
            ] as [Src, string][]).map(([s, v]) => (
              <div
                key={s}
                className="s1 flex items-center justify-between gap-3 px-4 py-3"
              >
                <SrcChip s={s} />
                <span className="mono text-xs text-fg2">{v}</span>
              </div>
            ))}
          </div>
          <div className="mono hidden text-center text-xs text-accent lg:block">
            + context
            <br />⟶<br />
            assessment
          </div>
          <Card level={3} className="p-6">
            <div className="eyebrow mb-2">PaymentService.java</div>
            <div className="mb-4 flex items-center gap-3">
              <RiskBadge risk="High" />
              <Priority p="P1" />
            </div>
            <div className="space-y-2 text-sm text-fg2">
              {[
                "High churn",
                "High bug-fix activity",
                "High complexity",
                "Architecture cycle",
              ].map((e) => (
                <div key={e} className="flex items-center gap-2">
                  <Check size={14} className="text-ok" />
                  {e}
                </div>
              ))}
            </div>
            <p className="mt-4 border-t border-line pt-3 text-xs text-fg3">
              Any single signal alone would stay a candidate. Together they
              justify High risk
            </p>
          </Card>
        </div>
      </Section>

      <Section
        eyebrow="04 · Transformation"
        title="Five states of the refinery"
        desc="The same analytical bridge, explained checkpoint by checkpoint — healthier software requires human remediation followed by re-analysis"
      >
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {[
            "collection",
            "assessment",
            "risk",
            "prioritization",
            "verification",
          ].map((h, i) => (
            <Card key={h} level={i === 4 ? 2 : 1} className="p-3">
              <div className="overflow-hidden rounded-xl bg-deep">
                <RefineryFrame stage={i} />
              </div>
              <div className="mt-3 px-1">
                <div className="mono text-[11px] text-accent">
                  CHECKPOINT 0{i + 1}
                </div>
                <div className="font-bold">
                  {
                    [
                      "Evidence collection",
                      "Aggregation & assessment",
                      "Risk · Impact · Effort",
                      "Prioritization",
                      "Verification",
                    ][i]
                  }
                </div>
                <p className="text-xs text-fg3">
                  {
                    [
                      "Attach Git, SonarQube, architecture and optional SATD evidence to the same artifact",
                      "Normalize signals and assess a traceable technical-debt candidate",
                      "Explain risk, impact and estimated remediation effort",
                      "Rank evidence-backed interventions for human review",
                      "After human remediation, re-analyze and compare the evidence",
                    ][i]
                  }
                </p>
              </div>
            </Card>
          ))}
        </div>
      </Section>

      <Section
        eyebrow="05 · TRACE framework"
        title="Detect. Predict. Prioritize. Remediate."
        desc="These four goals guide the product. This prototype illustrates evidence review, risk assessment, prioritized work, and human-reviewed remediation; live prediction and remediation depend on configured services."
      >
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {[
            [
              "Evidence-based assessment",
              "Risk, impact and effort derived deterministically from evidence",
            ],
            [
              "Explainable priority",
              "Every rank shows its contributing signals and sources",
            ],
            [
              "Architecture intelligence",
              "Dependency graph, cycles, roots, leaves and hotspots",
            ],
            [
              "History & verification",
              "Snapshots, comparison and re-analysis that proves a fix worked",
            ],
          ].map(([t, d]) => (
            <Card key={t}>
              <h3 className="mb-2 font-bold">{t}</h3>
              <p className="text-fg2">{d}</p>
            </Card>
          ))}
        </div>
      </Section>

      <Section
        id="assessment"
        eyebrow="06 · Risk · Impact · Effort"
        title="Three questions behind every priority"
      >
        <div className="grid gap-4 md:grid-cols-3">
          {[
            [
              "Risk",
              "How likely is this artifact to cause defects or slow change?",
              "High churn + bug-fix + complexity + cycle",
            ],
            [
              "Impact",
              "What breaks or slows down if it stays as-is?",
              "Fan-in 9 · co-changes with 3 files",
            ],
            [
              "Effort",
              "How much work to remediate?",
              "~14h · Medium · 3 related files",
            ],
          ].map(([t, q, e]) => (
            <Card key={t} level={2}>
              <div className="text-2xl font-extrabold">{t}</div>
              <p className="mt-1 text-fg2">{q}</p>
              <div className="mono mt-4 rounded-lg bg-deep px-3 py-2 text-xs text-accent">
                {e}
              </div>
            </Card>
          ))}
        </div>
      </Section>

      <Section
        id="arch"
        eyebrow="07 · Architecture intelligence"
        title="See the software system itself"
      >
        <Card level={1} className="p-4">
          <ArchitecturePreview />
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <p className="text-xs text-fg2">
              Follow containment from repository to module to file, then trace
              directed dependencies — a cycle identifies change coupling, not a
              confirmed defect
            </p>
            <Button size="sm" variant="secondary" to="/app/architecture">
              See architecture intelligence
            </Button>
          </div>
        </Card>
      </Section>

      <Section
        id="backlog"
        eyebrow="08 · Debt backlog"
        title="A ranked backlog that explains itself"
      >
        <div className="s1 overflow-x-auto">
          <table className="tbl min-w-[720px]">
            <thead>
              <tr>
                <th>Priority</th>
                <th>Artifact</th>
                <th>Risk</th>
                <th>Impact</th>
                <th>Effort</th>
                <th>Evidence</th>
              </tr>
            </thead>
            <tbody>
              {debts.slice(0, 4).map((d) => (
                <tr key={d.id}>
                  <td>
                    <Priority p={d.priority} />
                  </td>
                  <td className="mono text-xs">{d.file}</td>
                  <td>
                    <RiskBadge risk={d.risk} />
                  </td>
                  <td>
                    <Level v={d.impact} />
                  </td>
                  <td>
                    <Level v={d.effort} />
                  </td>
                  <td className="mono text-xs text-fg2">{d.ev} signals</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section
        id="intelligence"
        eyebrow="09 · Remediation"
        title="Evidence first, informed action next"
        desc="Deterministic assessment stays at the center — forecasts and AI assistance add context, not new measurements"
      >
        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <div className="eyebrow mb-3 text-med">
              Projected future / estimates
            </div>
            <h3 className="mb-2 text-lg font-bold">
              What if current patterns continue?
            </h3>
            <p className="text-sm text-fg2">
              Explore debt trajectories, uncertainty and local maintenance
              pressure — never a guaranteed future outcome
            </p>
            <Button
              size="sm"
              variant="secondary"
              className="mt-4"
              to="/app/outlook"
            >
              See outlook
            </Button>
          </Card>
          <Card>
            <div className="eyebrow mb-3">AI-assisted / human-controlled</div>
            <h3 className="mb-2 text-lg font-bold">
              A proposed change, not an autonomous fix
            </h3>
            <p className="text-sm text-fg2">
              Inspect the why, affected files and diff — review and approve
              before applying approved changes to a dedicated branch, then
              re-analyze and verify
            </p>
            <Button
              size="sm"
              variant="secondary"
              className="mt-4"
              to="/app/remediation?items=TD-101"
            >
              Open remediation workflow
            </Button>
          </Card>
        </div>
      </Section>
      <Section
        id="evolution"
        eyebrow="10 · Historical improvement & verification"
        title="Prove the debt went away"
      >
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <div className="mb-2 text-sm font-bold">
              Debt items across snapshots
            </div>
            <LineChart data={trend} keyName="debt" />
          </Card>
          <Card level={3} className="p-6">
            <div className="eyebrow mb-4">Snapshot AN-041 → AN-042</div>
            <div className="space-y-4">
              {[
                ["Complexity", 24, 11],
                ["Smells", 8, 2],
                ["Cycles", 3, 1],
                ["High-risk items", 11, 6],
              ].map(([l, a, b]) => (
                <div
                  key={l as string}
                  className="flex items-center justify-between border-b border-line pb-3 last:border-0"
                >
                  <span className="text-fg2">{l}</span>
                  <Delta from={a} to={b} />
                </div>
              ))}
            </div>
          </Card>
        </div>
      </Section>

      <Section
        id="connection"
        eyebrow="11 · Repository connection"
        title="Works with the tools you already run"
      >
        <div className="flex flex-wrap gap-3">
          {[
            "GitHub",
            "SonarQube Community Build",
            "Git history",
            "Developer tools",
          ].map((i) => (
            <span key={i} className="s1 px-5 py-3 font-semibold">
              {i}
            </span>
          ))}
        </div>
        <p className="mt-4 text-sm text-fg3">
          TRACE complements your toolchain. It does not replace SonarQube,
          CI/CD or your tracker
        </p>
      </Section>

      <Section
        id="cli"
        eyebrow="12 · Developer access"
        title="Connect your engineering workflow"
        desc="The CLI provides a terminal entry point into the same evidence pipeline — it is separate from web sign in"
      >
        <div className="grid gap-4 lg:grid-cols-[1fr_1.2fr]">
          <Card>
            <ol className="space-y-3 text-sm text-fg2">
              {[
                "Install the CLI",
                "Authenticate through GitHub",
                "Connect the repository",
                "Run analysis",
                "View results in TRACE",
              ].map((step, index) => (
                <li key={step} className="flex gap-3">
                  <span className="mono text-accent">0{index + 1}</span>
                  {step}
                </li>
              ))}
            </ol>
            <Button className="mt-5" size="sm" variant="secondary" to="/cli">
              <Terminal size={14} />
              CLI tool guide
            </Button>
          </Card>
          <Card>
            <Code title="Conceptual CLI workflow">{`1. Install the CLI provided by your deployment\n2. Authenticate using its documented flow\n3. Connect a repository\n4. Run the configured analysis workflow`}</Code>
            <p className="mt-3 text-xs text-fg3">
              Illustrative commands only — CLI availability depends on your
              deployment; these commands are documentation, not executed
              operations
            </p>
          </Card>
        </div>
      </Section>

      <section className="landing-container pb-20">
        <div className="s3 flex flex-col items-start justify-between gap-6 p-8 md:flex-row md:items-center md:p-12">
          <div>
            <h2 className="text-3xl font-extrabold">
              Connect a repository. Get your first snapshot
            </h2>
            <p className="mt-2 text-fg2">
              Read-only access. No code is modified
            </p>
          </div>
          <Button size="lg" to="/login">
            <Github size={20} />
            Continue with GitHub
          </Button>
        </div>
      </section>
      <footer className="border-t border-line py-10">
        <div className="landing-container">
          <div className="grid gap-8 md:grid-cols-[1.5fr_1fr_1fr_1fr]">
            <div>
              <Logo size={24} />
              <p className="mt-3 max-w-xs text-xs text-fg3">
                Multi-source evidence, explainable technical debt and
                human-controlled engineering decisions
              </p>
            </div>
            {[
              [
                "Workflow",
                [
                  ["How it works", "#how"],
                  ["Evidence", "#evidence"],
                  ["Assessment", "#assessment"],
                ],
              ],
              [
                "Intelligence",
                [
                  ["Architecture", "#arch"],
                  ["Debt backlog", "#backlog"],
                  ["Remediation", "#intelligence"],
                ],
              ],
              [
                "Progress",
                [
                  ["Verification", "#evolution"],
                  ["Repository connection", "#connection"],
                  ["Developer access", "#cli"],
                ],
              ],
            ].map(([heading, links]) => (
              <div key={heading as string}>
                <h3 className="mb-3 text-xs font-bold">{heading as string}</h3>
                <div className="flex flex-col gap-2">
                  {(links as [string, string][]).map(([label, href]) => (
                    <a
                      key={label}
                      href={href}
                      className="text-xs text-fg2 hover:text-fg"
                    >
                      {label}
                    </a>
                  ))}
                </div>
              </div>
            ))}
          </div>
          <div className="mt-8 border-t border-line pt-4 text-[11px] text-fg3">
            TRACE brings repository evidence, assessment and
            human-reviewed remediation into one workflow.
          </div>
        </div>
      </footer>
    </div>
  )
}

/* ---------------- Login ---------------- */
export function Login() {
  const navigate = useNavigate()
  const { store } = usePrototype()
  useEffect(() => {
    if (store.authenticated) navigate("/app/repositories", { replace: true })
  }, [store.authenticated, navigate])
  const [st, setSt] = useState<"idle" | "loading" | "error">("idle")
  const [error, setError] = useState("")
  const go = async () => {
    setSt("loading")
    setError("")
    try {
      startGitHubSignIn()
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "GitHub authentication failed. Retry.",
      )
      setSt("error")
    }
  }
  return (
    <div className="dotgrid relative grid min-h-full lg:grid-cols-2">
      <Button
        variant="tertiary"
        to="/"
        className="absolute left-6 top-6 z-10 !h-10 !w-10 !p-0 lg:left-12 lg:top-12"
      >
        <ArrowLeft size={18} />
        <span className="sr-only">Back</span>
      </Button>
      <div className="relative hidden overflow-hidden border-r border-line px-12 pb-12 pt-28 lg:flex lg:flex-col lg:justify-center">
        <div className="pointer-events-none absolute -bottom-40 -left-20 h-[500px] w-[500px] rounded-full bg-[#511b9d]/30 blur-3xl" />
        <div className="relative mx-auto w-full max-w-xl">
          <h2 className="text-4xl font-extrabold leading-tight">
            Evidence in
            <br />
            Explainable priorities out
          </h2>
          <div className="mt-8 s3 p-3">
            <RefineryFrame stage={1} />
          </div>
        </div>
        <p className="relative mx-auto mt-8 w-full max-w-xl mono text-xs text-fg3">
          OBSERVATION → EVIDENCE → ASSESSMENT → PRIORITY → VERIFICATION
        </p>
      </div>
      <div className="flex items-center justify-center p-6 pt-20 lg:p-12 lg:pt-28">
        <div className="w-full max-w-md">
          <Card level={3} className="p-8">
            <h1 className="text-2xl font-extrabold">Sign in to TRACE</h1>
            <p className="mt-1 text-fg2">
              Use your GitHub account to select repositories for analysis
            </p>
            <div className="mt-6 space-y-3">
              {st === "error" && (
                <ErrorState
                  title="GitHub authentication failed"
                  desc={error}
                  actions={
                    <Button size="sm" variant="secondary" onClick={go}>
                      Retry
                    </Button>
                  }
                />
              )}
              <Button
                size="lg"
                className="w-full"
                loading={st === "loading"}
                onClick={go}
              >
                <Github size={20} />
                {st === "loading"
                  ? "Connecting to GitHub…"
                  : "Continue with GitHub"}
              </Button>
            </div>
            <ul className="mt-6 space-y-3 border-t border-line pt-6 text-sm text-fg2">
              <li className="flex gap-3">
                <Eye size={16} className="mt-0.5 shrink-0 text-accent" />
                Browse repository metadata, branches, and commit history
              </li>
              <li className="flex gap-3">
                <Lock size={16} className="mt-0.5 shrink-0 text-accent" />
                TRACE keeps GitHub authorization on the backend; credentials
                are not stored in this browser
              </li>
              <li className="flex gap-3">
                <ShieldCheck
                  size={16}
                  className="mt-0.5 shrink-0 text-accent"
                />
                Sign in through GitHub OAuth and revoke access in your GitHub
                account settings
              </li>
            </ul>
          </Card>
          <div className="s1 mt-4 p-4">
            <div className="mb-2 flex items-center gap-2 text-sm font-semibold">
              <Terminal size={15} className="text-accent" />
              Prefer the terminal?
            </div>
            <p className="text-sm text-fg2">
              CLI availability and sign-in commands depend on your deployment.
            </p>
            <Link
              to="/cli"
              className="mt-2 inline-block text-xs text-accent hover:underline"
            >
              CLI documentation →
            </Link>
          </div>
        </div>
      </div>
    </div>
  )
}
export { Loader2, XCircle, GitBranch }
