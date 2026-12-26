import { useRepositoryData } from "./RepositoryData"
import { createContext, useContext, useEffect, useState } from "react"
import {
  NavLink,
  Outlet,
  useNavigate,
  Link,
  useLocation,
  Navigate,
} from "react-router"
import {
  LayoutDashboard,
  FolderGit2,
  ListChecks,
  Flame,
  Network,
  TrendingUp,
  History,
  Settings,
  LifeBuoy,
  Sun,
  Moon,
  Search,
  Bell,
  GitBranch,
  Camera,
  ChevronDown,
  Menu,
  X,
  Fingerprint,
  Sparkles,
  Activity,
  ShieldCheck,
  Terminal,
  LayoutTemplate,
  FileText,
  GitCompare,
  Bug,
  PanelLeftClose,
  PanelLeftOpen,
  ArrowLeft,
} from "lucide-react"
import { Logo } from "./pages/Public"
import { ToastProvider, cx, SrcChip, Dialog, Button, Empty } from "./ui"
import { debts, snapshots, type repos as repositoryRecords } from "./data"
import { PrototypeProvider, usePrototype } from "./Prototype"
import { AssistantEntry } from "./Assistant"
import { hasServiceConnection, isAnalysisIntegrationAvailable, requestService } from "./integration"
import { ConnectionState, LogoutAction } from "./PrototypeControls"

const ThemeCtx = createContext<{
  theme: "dark" | "light"
  toggle: () => void
}>({
  theme: "dark",
  toggle: () => {},
})
export const useTheme = () => useContext(ThemeCtx)
export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<"dark" | "light">("dark")
  useEffect(() => {
    document.documentElement.dataset.theme = theme
  }, [theme])
  return (
    <ThemeCtx.Provider
      value={{
        theme,
        toggle: () => setTheme((t) => (t === "dark" ? "light" : "dark")),
      }}
    >
      {children}
    </ThemeCtx.Provider>
  )
}
export function Root() {
  return (
    <ThemeProvider>
      <PrototypeProvider>
        <ToastProvider>
          <Outlet />
        </ToastProvider>
      </PrototypeProvider>
    </ThemeProvider>
  )
}

const main: { to: string; l: string; i: typeof History; disabled?: boolean }[] = [
  { to: "overview", l: "Overview", i: LayoutDashboard },
  { to: "repositories", l: "Repositories", i: FolderGit2 },
  { to: "history", l: "Analysis history", i: History },
  { to: "monitor", l: "Analysis progress", i: Activity },
  { to: "backlog", l: "Debt Backlog", i: ListChecks },
  { to: "remediation", l: "Remediation", i: ShieldCheck },
  { to: "assistant", l: "AI Assistant", i: Sparkles },
  { to: "hotspots", l: "Hotspots", i: Flame },
  { to: "architecture", l: "Architecture", i: Network },
  { to: "satd", l: "SATD Comments", i: FileText },
  { to: "evolution", l: "Evolution", i: TrendingUp },
]
const more = [
  { to: "evidence", l: "Evidence", i: Fingerprint },
  { to: "compare", l: "Compare", i: GitCompare },
  { to: "outlook", l: "Future outlook", i: TrendingUp },
]

// Detail routes belong to the sidebar section they were reached from
function sectionFor(pathname: string) {
  if (pathname.startsWith("/app/debt/")) return "backlog"
  if (/^\/app\/(history\/|ai\/)/.test(pathname)) return "history"
  if (/^\/app\/(repositories\/|configure)/.test(pathname))
    return "repositories"
  return null
}

// Contextual back for detail and task pages; sidebar destinations rely on the sidebar instead
const backFallback: [RegExp, string, string][] = [
  [/^\/app\/debt\//, "/app/backlog", "Debt backlog"],
  [/^\/app\/repositories\//, "/app/repositories", "Repositories"],
  [/^\/app\/(configure|monitor)/, "/app/repositories", "Repositories"],
  [/^\/app\/history\//, "/app/history", "Analysis history"],
  [/^\/app\/ai\//, "/app/history?view=ai", "AI analysis"],
  [/^\/app\/compare/, "/app/history", "Analysis history"],
  [/^\/app\/cli/, "/app/settings", "Settings"],
]
function BackBar({ pathname }: { pathname: string }) {
  const navigate = useNavigate()
  const match = backFallback.find(([pattern]) => pattern.test(pathname))
  if (!match) return null
  const [, fallback, label] = match
  const hasHistory = (window.history.state?.idx ?? 0) > 0
  return (
    <div className="sticky -top-6 z-20 -mx-4 mb-4 bg-bg/85 px-4 py-2 backdrop-blur md:-mx-8 md:px-8 lg:-mx-12 lg:px-12">
      <Button
        size="sm"
        variant="tertiary"
        className="!px-2"
        onClick={() => (hasHistory ? navigate(-1) : navigate(fallback))}
      >
        <ArrowLeft size={15} />
        {hasHistory ? "Back" : `Back to ${label}`}
      </Button>
    </div>
  )
}

function repositoryContext(
  pathname: string,
  search: string,
  target: string,
  repos: typeof repositoryRecords,
) {
  const name = pathname.startsWith("/app/repositories/")
    ? pathname.split("/").pop()
    : pathname === "/app/configure" || pathname === "/app/monitor"
      ? (new URLSearchParams(search).get("repository") ?? target)
      : target
  return repos.find((repository) => repository.name === name) ?? repos[0]
}

function Palette({ onClose }: { onClose: () => void }) {
  const { debts, snapshots, archNodes } = useRepositoryData()
  const { store, selectRepository } = usePrototype()
  const repos = store.repositories
  const [q, setQ] = useState("")
  const nav = useNavigate()
  const all = [
    ...repos.map((r) => ({
      t: "Repository",
      n: r.name,
      to: `/app/repositories/${r.name}`,
    })),
    ...debts.map((d) => ({
      t: "Debt item",
      n: `${d.id} · ${d.file}`,
      to: `/app/debt/${d.id}`,
    })),
    ...debts.map((d) => ({ t: "File", n: d.file, to: "/app/files" })),
    ...[...new Set(archNodes.map((node) => node.cl))].map((m) => ({
      t: "Module",
      n: m,
      to: "/app/architecture",
    })),
    {
      t: "Evidence",
      n: `Cognitive complexity · ${debts[0].file}`,
      to: "/app/evidence",
    },
    ...snapshots.map((s) => ({
      t: "Snapshot",
      n: `#${s.id} · ${s.commit}`,
      to: `/app/history/${s.id}`,
    })),
  ]
    .filter(
      (x) =>
        x.n.toLowerCase().includes(q.toLowerCase()),
    )
    .slice(0, 9)
  return (
    <Dialog title="Search repository evidence" onClose={onClose}>
      <div className="w-full overflow-hidden">
        <div className="flex items-center gap-3 border-b border-line px-4">
          <Search size={16} className="text-fg3" />
          <input
            autoFocus
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => e.key === "Escape" && onClose()}
            placeholder="Search repositories, files, debt items, modules, evidence, snapshots"
            className="h-14 w-full bg-transparent outline-none placeholder:text-fg3"
          />
        </div>
        <ul className="max-h-80 overflow-y-auto p-2">
          {all.length === 0 && (
            <li className="p-6 text-center text-fg3">
              No results for “{q}”. Try a file name or snapshot ID
            </li>
          )}
          {all.map((r, i) => (
            <li key={i}>
              <button
                className="flex w-full items-center justify-between gap-3 rounded-xl px-3 py-2.5 text-left hover:bg-surface2"
                onClick={() => {
                  if (r.t === "Repository") selectRepository(r.n)
                  nav(r.to)
                  onClose()
                }}
              >
                <span className="mono truncate text-xs">{r.n}</span>
                <span className="eyebrow shrink-0 rounded-md border border-line px-2 py-0.5">
                  {r.t}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </Dialog>
  )
}

function Nav({
  onNav,
  collapsed = false,
}: {
  onNav?: () => void
  collapsed?: boolean
}) {
  const { theme, toggle } = useTheme()
  const { store, selectRepository } = usePrototype()
  const repos = store.repositories
  const location = useLocation()
  const navigate = useNavigate()
  const [repositoryMenu, setRepositoryMenu] = useState(false)
  const repository = repositoryContext(
    location.pathname,
    location.search,
    store.analysis.target,
    repos,
  )
  const link = (n: typeof main[number]) => {
    if (n.disabled)
      return (
        <button
          key={n.to}
          type="button"
          disabled
          title="Analysis APIs are not integrated yet"
          aria-label={`${n.l}, coming soon`}
          className={cx(
            "flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left text-[13.5px] font-medium text-fg3 opacity-70",
            collapsed && "justify-center",
          )}
        >
          <n.i size={17} className="shrink-0" />
          {!collapsed && <>{n.l}<span className="ml-auto text-[10px]">Soon</span></>}
        </button>
      )
    return (
      <NavLink
        key={n.to}
        to={`/app/${n.to}`}
        title={collapsed ? n.l : undefined}
        aria-label={collapsed ? n.l : undefined}
        onClick={onNav}
        className={({ isActive }) =>
          cx(
            "flex items-center gap-3 rounded-xl px-3 py-2 text-[13.5px] font-medium transition-colors",
            collapsed && "justify-center",
            isActive || sectionFor(location.pathname) === n.to
              ? "selection-active"
              : "text-fg2 hover:bg-surface2 hover:text-fg",
          )
        }
      >
        <n.i size={17} className="shrink-0" />
        {!collapsed && n.l}
      </NavLink>
    )
  }
  return (
    <div className="flex h-full flex-col gap-1 p-4">
      <Link to="/" aria-label="TRACE home" className="mb-4 px-2">
        <Logo compact={collapsed} />
      </Link>
      {!collapsed && repository && (
        <div className="s1 mb-3 !rounded-xl p-1">
          <button
            type="button"
            onClick={() => setRepositoryMenu(!repositoryMenu)}
            aria-expanded={repositoryMenu}
            className="flex w-full items-start gap-2 rounded-xl p-2 text-left hover:bg-surface2"
          >
            <div className="min-w-0 flex-1">
              <div className="eyebrow mb-1">Current repository</div>
              <div className="mono break-all text-xs font-semibold">
                {repository.name}
              </div>
              <div className="mt-1 text-[11px] text-fg3">
                Viewing project data for this repository
              </div>
              <div className="mono mt-1 flex items-center gap-1.5 text-[11px] text-fg3">
                <GitBranch size={11} />
                {location.pathname === "/app/monitor"
                  ? store.analysis.branch
                  : repository.branch}{" "}
                · {repository.snapshot}
              </div>
            </div>
            <ChevronDown
              size={16}
              className={cx(
                "mt-1 shrink-0 text-fg3 transition-transform",
                repositoryMenu && "rotate-180",
              )}
            />
          </button>
          {repositoryMenu && (
            <div className="border-t border-line p-1 pt-2">
              {repos
                .filter((item) => !store.removed.includes(item.name))
                .map((item) => (
                  <button
                    type="button"
                    key={item.name}
                    onClick={() => {
                      setRepositoryMenu(false)
                      selectRepository(item.name)
                      navigate(`/app/repositories/${item.name}`)
                      onNav?.()
                    }}
                    className={cx(
                      "flex w-full items-center justify-between rounded-lg px-2 py-2 text-left text-xs hover:bg-surface2",
                      item.name === repository.name && "selection-active",
                    )}
                  >
                    <span className="mono">{item.name}</span>
                    <span className="text-fg3">{item.branch}</span>
                  </button>
                ))}
            </div>
          )}
        </div>
      )}
      {!collapsed && !repository && hasServiceConnection && (
        <div className="s1 mb-3 !rounded-xl p-3">
          <div className="eyebrow mb-1">GitHub account</div>
          <div className="truncate text-xs font-semibold">
            {store.currentUser?.login ?? store.user ?? "Authenticated user"}
          </div>
          <div className="mt-1 text-[11px] text-fg3">
            Select a repository to view its GitHub metadata.
          </div>
        </div>
      )}
      <nav className="flex flex-col gap-1" aria-label="Primary">
        {main.map(link)}
      </nav>
      {!collapsed && <div className="eyebrow mb-1 mt-4 px-3">Explore</div>}
      <nav className="flex flex-col gap-0.5" aria-label="Secondary">
        {more.map(link)}
      </nav>
      <div className="mt-auto flex flex-col gap-1 border-t border-line pt-3">
        {link({ to: "cli", l: "CLI tool", i: Terminal })}
        {link({ to: "settings", l: "Settings", i: Settings })}
        <LogoutAction compact={collapsed} />
        {!collapsed && (
          <div className="mt-2 flex items-center justify-between gap-2 rounded-xl bg-surface2 p-2">
            <div className="flex min-w-0 items-center gap-2">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#bfa8df] to-[#511b9d] text-xs font-bold text-white">
                U
              </span>
              <div className="min-w-0 text-xs">
                <div className="truncate font-semibold">{store.user}</div>
                <div className="truncate text-fg3">
                  {store.authenticated
                    ? "GitHub connected"
                    : "Connection required"}
                </div>
              </div>
            </div>
            <button
              className="iconbtn !h-8 !w-8"
              onClick={toggle}
              aria-label={`Switch to ${
                theme === "dark" ? "light" : "dark"
              } theme`}
            >
              {theme === "dark" ? <Sun size={14} /> : <Moon size={14} />}
            </button>
          </div>
        )}
      </div>
    </div>
  )
}

export function AppShell() {
  const { snapshots, repository: evidenceRepository } = useRepositoryData()
  const [open, setOpen] = useState(true)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [pal, setPal] = useState(false)
  const loc = useLocation()
  const { store, selectRepository, checkingSession, refreshRepositories } =
    usePrototype()
  const repos = store.repositories
  const repository = repositoryContext(
    loc.pathname,
    loc.search,
    store.analysis.target,
    repos,
  )
  const navigate = useNavigate()
  useEffect(() => {
    setMobileOpen(false)
  }, [loc.pathname])
  useEffect(() => {
    const name = loc.pathname.startsWith("/app/repositories/")
      ? decodeURIComponent(loc.pathname.split("/").pop() ?? "")
      : new URLSearchParams(loc.search).get("repository")
    const selected = repos.find(
      (item) => item.name === name && !store.removed.includes(item.name),
    )
    if (
      store.authenticated &&
      selected &&
      selected.name !== store.analysis.target
    )
      selectRepository(selected.name)
  }, [
    loc.pathname,
    loc.search,
    store.authenticated,
    store.analysis.target,
    repos,
  ])
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault()
        setPal(true)
      }
      if (e.key === "Escape") setPal(false)
    }
    window.addEventListener("keydown", h)
    return () => window.removeEventListener("keydown", h)
  }, [])
  const sel = "input !h-10 !w-auto cursor-pointer !text-[13px] mono"
  if (checkingSession)
    return (
      <Empty
        icon={<ShieldCheck />}
        title="Authenticating"
        desc="Checking your GitHub session."
      />
    )
  if (!store.authenticated) return <Navigate to="/" replace />
  const liveRepositoryDirectory =
    hasServiceConnection && loc.pathname === "/app/repositories"
  const analysisHistory = loc.pathname === "/app/history"
  const analysisProgress = loc.pathname === "/app/monitor"
  const analysisOverview = loc.pathname === "/app/overview"
  const analysisFiles = loc.pathname === "/app/files" || loc.pathname.startsWith("/app/files/")
  const analysisArchitecture = loc.pathname === "/app/architecture"
  const analysisComments = loc.pathname === "/app/satd"
  const analysisTrend = loc.pathname === "/app/evolution"
  if (!repository && !liveRepositoryDirectory && !analysisHistory && !analysisProgress && !analysisOverview && !analysisFiles && !analysisArchitecture && !analysisComments && !analysisTrend)
    return (
      <Empty
        icon={<FolderGit2 />}
        title={
          store.repositoryError
            ? "Repositories could not be accessed"
            : "No repositories available"
        }
        desc={
          store.repositoryError ||
          "Review the repositories permitted for your GitHub App installation."
        }
        cta={
          <>
            <Button size="sm" onClick={refreshRepositories}>
              Retry
            </Button>
            <LogoutAction />
          </>
        }
      />
    )
  const repositoryPage =
    /^\/app\/(repositories|configure|monitor|settings|cli|states)(\/|$)/.test(
      loc.pathname,
    )
  const hasRepository =
    repos.some((item) => item.name === store.analysis.target) &&
    !store.removed.includes(store.analysis.target)
  if (hasRepository && !analysisFiles && !analysisArchitecture && !analysisComments && !analysisTrend && evidenceRepository.name !== store.analysis.target &&
      !["/app/repositories", "/app/settings", "/app/cli", "/app/states", "/app/monitor", "/app/history", "/app/overview", "/app/files"].includes(loc.pathname))
    return <Empty icon={<FolderGit2 />} title="Repository evidence required" desc={`${repository.name} has no loaded evidence snapshot. Analysis APIs are not integrated yet.`} cta={<><Button disabled={!isAnalysisIntegrationAvailable} title="Analysis APIs are not integrated yet" to="/app/monitor?run=1">Run analysis</Button><Button variant="secondary" to="/app/repositories">Repositories</Button></>} />
  if ((loc.pathname.startsWith("/app/repositories/") || new URLSearchParams(loc.search).has("repository")) && repository.name !== store.analysis.target && !store.removed.includes(repository.name))
    return <Empty icon={<FolderGit2 />} title="Opening repository" desc={`${repository.name} · loading repository context`} />
  return (
    <div className="flex h-full bg-bg">
      <Link
        className="skip-link"
        to={loc.pathname + "#main-content"}
        onClick={(event) => {
          event.preventDefault()
          document.getElementById("main-content")?.focus()
        }}
      >
        Skip to main content
      </Link>
      <aside
        className={cx(
          "hidden shrink-0 overflow-y-auto border-r border-line bg-deep lg:block",
          open ? "w-64" : "w-20",
        )}
      >
        <Nav collapsed={!open} />
      </aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-72 overflow-y-auto bg-deep">
            <Nav onNav={() => setMobileOpen(false)} />
          </div>
          <button
            aria-label="Close navigation"
            className="flex-1 bg-black/50"
            onClick={() => setMobileOpen(false)}
          />
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 shrink-0 items-center gap-2 border-b border-line bg-bg/90 px-4 backdrop-blur md:px-6">
          <button
            className="iconbtn lg:hidden"
            onClick={() => setMobileOpen(!mobileOpen)}
            aria-label={mobileOpen ? "Close navigation" : "Open navigation"}
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X size={18} /> : <Menu size={18} />}
          </button>
          <button
            className="iconbtn hidden lg:inline-flex"
            onClick={() => setOpen(!open)}
            aria-expanded={open}
            aria-label={open ? "Collapse sidebar" : "Expand sidebar"}
            title={open ? "Collapse sidebar" : "Expand sidebar"}
          >
            {open ? <PanelLeftClose size={18} /> : <PanelLeftOpen size={18} />}
          </button>
          {repository ? (
            <div className="hidden items-center gap-2 md:flex">
            <select
              aria-label="Repository context"
              className={sel}
              value={repository.name}
              onChange={(event) => {
                const target = repos.find(
                  (item) => item.name === event.target.value,
                )!
                selectRepository(target.name)
                navigate(`/app/repositories/${target.name}`)
              }}
            >
              {repos
                .filter(
                  (item) =>
                    !store.removed.includes(item.name) ||
                    item.name === repository.name,
                )
                .map((r) => (
                  <option key={r.name} value={r.name}>
                    {r.name}
                    {store.removed.includes(r.name) ? " · hidden record" : ""}
                  </option>
                ))}
            </select>
            <span className="mono text-xs text-fg3">
              {loc.pathname === "/app/monitor"
                ? store.analysis.branch
                : repository.branch}
            </span>
            {snapshots.length ? (
              <select
                aria-label="Inspect analysis snapshot"
                className={sel}
                value={
                  loc.pathname.startsWith("/app/history/")
                    ? loc.pathname.split("/").pop()
                    : repository.snapshot
                }
                onChange={(event) =>
                  navigate(`/app/history/${event.target.value}`)
                }
              >
                {[...snapshots].reverse().map((s) => (
                  <option key={s.id} value={s.id}>
                    #{s.id} · {s.date}
                  </option>
                ))}
              </select>
            ) : (
              <span className="mono text-xs text-fg3">
                {repository.snapshot} · summary only
              </span>
            )}
            </div>
          ) : (
            <span className="hidden text-xs text-fg2 md:inline">
              {store.currentUser?.login ?? store.user}
            </span>
          )}
          <button
            onClick={() => setPal(true)}
            className="ml-auto flex h-10 min-w-0 flex-1 items-center gap-2 rounded-xl border border-line bg-deep px-3 text-left text-fg3 hover:border-linestrong md:max-w-xs md:flex-none md:flex-1"
            aria-label="Open search"
          >
            <Search size={15} />
            <span className="truncate text-[13px]">Search…</span>
            <kbd className="mono ml-auto hidden rounded border border-line px-1.5 text-[10px] md:block">
              ⌘K
            </kbd>
          </button>

          <Link
            to="/app/settings"
            className="flex h-10 w-10 items-center justify-center rounded-full bg-gradient-to-br from-[#bfa8df] to-[#511b9d] text-xs font-bold text-white"
            aria-label="User menu"
          >
            U
          </Link>
        </header>
        <ConnectionState />
        <main
          id="main-content"
          tabIndex={-1}
          className="flex-1 overflow-y-auto"
        >
          <div
            key={`${store.analysis.target}:${loc.pathname}:${loc.search}`}
            className="fade-up mx-auto w-full max-w-[1440px] px-4 py-6 md:px-8 lg:px-12"
          >
            <BackBar pathname={loc.pathname} />
              {!repositoryPage && !analysisHistory && !analysisProgress && !analysisOverview && !analysisFiles && !analysisArchitecture && !analysisComments && !analysisTrend &&
            !hasRepository ? (
              <Empty
                icon={<FolderGit2 />}
                title={
                  hasRepository
                    ? `No detailed evidence available for ${store.analysis.target}`
                    : "Select a repository"
                }
                desc={
                  hasRepository
                    ? "Run an analysis to collect repository-specific evidence. Existing information from other repositories is not shown."
                    : "Choose a repository from your workspace to continue."
                }
                cta={
                  <Button
                    size="sm"
                    to={hasRepository ? "/app/monitor" : "/app/repositories"}
                  >
                    {hasRepository ? "Run analysis" : "Select repository"}
                  </Button>
                }
              />
            ) : (
              <Outlet />
            )}
          </div>
        </main>
      </div>
      {hasRepository && <AssistantEntry key={store.analysis.target} />}
      {pal && <Palette onClose={() => setPal(false)} />}
    </div>
  )
}
function BoxMark() {
  return (
    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-p7 font-bold text-white">
      T
    </span>
  )
}
export { Camera, ChevronDown, FileText, Bug, SrcChip }
