import { getRepositoryData } from "./catalog"

export const analysisStages = [
  { name: "Repository ingestion", detail: "Validate repository, branch and source snapshot" },
  { name: "Git / history analysis", detail: "Evaluate churn, bug-fix activity and co-change" },
  { name: "Static-analysis evidence", detail: "Validate complexity, smells and static findings" },
  { name: "Architecture analysis", detail: "Resolve directed dependencies and cycles" },
  { name: "SATD", detail: "Include self-admitted debt comments when enabled" },
  { name: "Evidence aggregation", detail: "Normalize signals per file and module" },
  { name: "Debt assessment", detail: "Assess candidates from converging evidence" },
  { name: "Risk / impact / effort", detail: "Evaluate maintenance risk and intervention effort" },
  { name: "Prioritization", detail: "Rank candidates using explainable assessment" },
  { name: "Backlog / insights", detail: "Finalize assessment and comparison context" },
]
export const stagesFor = (satd: boolean) => analysisStages.filter((stage) => satd || stage.name !== "SATD")

export function validateAnalysisStage(repository: string, branch: string, stage: string) {
  const data = getRepositoryData(repository)
  const files = new Set(data.archNodes.map((node) => `${node.id}.java`))
  if (repository !== data.repository.name || branch !== data.repository.branch)
    throw new Error("Repository evidence is not available for this branch. Review configuration.")
  if (stage === "Git / history analysis" && data.debts.some((debt) => debt.churn < debt.bugfix))
    throw new Error("Git history evidence could not be validated.")
  if (stage === "Architecture analysis" && data.architectureEdges.some(([from, to]) => !files.has(`${from}.java`) || !files.has(`${to}.java`)))
    throw new Error("Architecture dependencies could not be resolved.")
  if (stage === "Evidence aggregation" && data.evidence.some((item) => !files.has(item.artifact)))
    throw new Error("Evidence could not be matched to repository artifacts.")
  if (data.debts.some((debt) => !files.has(debt.file) || debt.cx < 0))
    throw new Error("Repository findings could not be validated.")
}
