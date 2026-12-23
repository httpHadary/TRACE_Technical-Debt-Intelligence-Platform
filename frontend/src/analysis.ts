export const analysisStages = [
  { id: "repository", label: "Repository ingestion", detail: "Repository identity, branch and source snapshot" },
  { id: "git", label: "Git / history analysis", detail: "Commit history, churn, bug fixes and co-change" },
  { id: "static", label: "Static-analysis evidence", detail: "Complexity, findings and code smells" },
  { id: "architecture", label: "Architecture analysis", detail: "Dependencies, boundaries and cycles" },
  { id: "satd", label: "Self-admitted debt", detail: "TODO and FIXME evidence where enabled" },
  { id: "evidence", label: "Evidence aggregation", detail: "Traceable signals grouped by repository artifact" },
  { id: "assessment", label: "Debt assessment", detail: "Converging evidence and debt candidates" },
  { id: "risk", label: "Risk / impact / effort", detail: "Explainable assessments and engineering effort" },
  { id: "priority", label: "Prioritization", detail: "Ranked backlog and investigation leads" },
  { id: "results", label: "Final analysis", detail: "Repository insights, comparison and analysis record" },
]
