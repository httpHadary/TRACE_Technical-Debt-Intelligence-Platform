import { createHashRouter, RouterProvider, Navigate } from "react-router"
import { Root, AppShell } from "./Shell"
import { Landing, Login } from "./pages/Public"
import { Repositories, RepoDetail, Configure, Monitor } from "./pages/Repos"
import {
  Overview,
} from "./pages/Insight"
import Architecture from "./LiveArchitecture"
import FilesTable from "./FilesTable"
import FileDetails from "./FileDetails"
import SatdComments from "./SatdComments"
import DebtTrend from "./DebtTrend"
import { AnalysisRecord, CompareAnalyses, PrototypeWorkspace, UnavailableFeature } from "./LiveResultViews"
import {
  Remediation,
  History,
} from "./pages/History"
import {
  SettingsPage,
  CliPage,
  PublicCli,
  ProductGuide,
  States,
} from "./pages/Misc"
import Assistant from "./Assistant"

const router = createHashRouter([
  {
    path: "/",
    Component: Root,
    children: [
      { index: true, Component: Landing },
      { path: "login", Component: Login },
      { path: "cli", Component: PublicCli },
      { path: "guide", Component: ProductGuide },
      {
        path: "app",
        Component: AppShell,
        children: [
          { index: true, element: <Navigate to="repositories" replace /> },
          { path: "repositories", Component: Repositories },
          { path: "repositories/:name", Component: RepoDetail },
          { path: "configure", Component: Configure },
          { path: "monitor", Component: Monitor },
          { path: "overview", Component: Overview },
          { path: "hotspots", element: <Navigate to="/app/files?view=hotspots" replace /> },
          { path: "backlog", element: <Navigate to="/app/files?view=backlog" replace /> },
          { path: "debt/:id", element: <UnavailableFeature title="Debt item unavailable">Individual backlog items are not available from the analysis API. Open file evidence from the backlog.</UnavailableFeature> },
          { path: "evidence", element: <Navigate to="/app/files?view=evidence" replace /> },
          { path: "architecture", element: <Architecture /> },
          { path: "files", Component: FilesTable },
          { path: "files/:fileId", Component: FileDetails },
          { path: "satd", Component: SatdComments },
          { path: "evolution", Component: DebtTrend },
          { path: "outlook", element: <Navigate to="/app/evolution" replace /> },
          { path: "compare", Component: CompareAnalyses },
          { path: "assistant", element: <PrototypeWorkspace><Assistant /></PrototypeWorkspace> },
          { path: "remediation", element: <PrototypeWorkspace><Remediation /></PrototypeWorkspace> },
          { path: "history", Component: History },
          { path: "history/:id", Component: AnalysisRecord },
          {
            path: "ai",
            element: <Navigate to="/app/history?view=ai" replace />,
          },
          { path: "ai/:id", element: <UnavailableFeature title="AI analysis record unavailable">The analysis API does not expose archived AI records.</UnavailableFeature> },
          {
            path: "activity",
            element: <Navigate to="/app/history?view=activity" replace />,
          },
          { path: "settings", Component: SettingsPage },
          { path: "cli", Component: CliPage },
          { path: "states", Component: States },
          { path: "*", element: <Navigate to="/app/repositories" replace /> },
        ],
      },
      { path: "*", element: <Navigate to="/" replace /> },
    ],
  },
])

export default function App() {
  return <RouterProvider router={router} />
}
