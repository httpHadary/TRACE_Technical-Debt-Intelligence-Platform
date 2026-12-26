import { createHashRouter, RouterProvider, Navigate } from "react-router"
import { Root, AppShell } from "./Shell"
import { Landing, Login } from "./pages/Public"
import { Repositories, RepoDetail, Configure, Monitor } from "./pages/Repos"
import {
  Overview,
  Hotspots,
  Backlog,
  DebtDetail,
  Evidence,
} from "./pages/Insight"
import Architecture from "./LiveArchitecture"
import FilesTable from "./FilesTable"
import FileDetails from "./FileDetails"
import SatdComments from "./SatdComments"
import DebtTrend from "./DebtTrend"
import {
  Compare,
  Remediation,
  History,
  SnapshotDetail,
  AiDetail,
} from "./pages/History"
import {
  SettingsPage,
  CliPage,
  PublicCli,
  ProductGuide,
  States,
} from "./pages/Misc"
import Assistant from "./Assistant"
import FutureOutlook from "./Intelligence"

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
          { path: "hotspots", Component: Hotspots },
          { path: "backlog", Component: Backlog },
          { path: "debt/:id", Component: DebtDetail },
          { path: "evidence", Component: Evidence },
          { path: "architecture", element: <Architecture /> },
          { path: "files", Component: FilesTable },
          { path: "files/:fileId", Component: FileDetails },
          { path: "satd", Component: SatdComments },
          { path: "evolution", Component: DebtTrend },
          { path: "outlook", Component: FutureOutlook },
          { path: "compare", Component: Compare },
          { path: "assistant", Component: Assistant },
          { path: "remediation", Component: Remediation },
          { path: "history", Component: History },
          { path: "history/:id", Component: SnapshotDetail },
          {
            path: "ai",
            element: <Navigate to="/app/history?view=ai" replace />,
          },
          { path: "ai/:id", Component: AiDetail },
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
