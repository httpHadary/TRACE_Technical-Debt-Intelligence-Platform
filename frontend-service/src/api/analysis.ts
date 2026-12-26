import { apiRequest } from "./client"

export type AnalysisRequest = {
  repository: string
  branch: string
  commitSha: string
}

export type AnalysisStage = {
  stage: string
  attempt: number
  status: string
  startedAt: string | null
  finishedAt: string | null
  errorMessage: string | null
}

export type AnalysisView = AnalysisRequest & {
  id: number
  commitDate: string | null
  status: string
  currentStage: string | null
  errorMessage: string | null
  createdAt: string
  startedAt: string | null
  finishedAt: string | null
  stages: AnalysisStage[]
}

export type AnalysisPage = {
  page: number
  size: number
  totalElements: number
  totalPages: number
  items: AnalysisView[]
}

export function getAnalyses(page = 0, size = 20, signal?: AbortSignal) {
  const query = new URLSearchParams({ page: String(page), size: String(size) })
  return apiRequest<AnalysisPage>(`/api/analyses?${query}`, { signal })
}

// The API has no repository filter. Collect matching records across its pages.
export async function getRepositoryAnalyses(repository: string, page: number, size: number, signal?: AbortSignal): Promise<AnalysisPage> {
  const matches: AnalysisView[] = []
  let sourcePage = 0
  let totalPages = 1
  do {
    const result = await getAnalyses(sourcePage, 100, signal)
    matches.push(...result.items.filter((item) => item.repository?.toLowerCase() === repository.toLowerCase()))
    totalPages = result.totalPages
    sourcePage += 1
  } while (sourcePage < totalPages)
  return {
    page,
    size,
    totalElements: matches.length,
    totalPages: Math.ceil(matches.length / size),
    items: matches.slice(page * size, (page + 1) * size),
  }
}

export function getAnalysis(id: number, signal?: AbortSignal) {
  return apiRequest<AnalysisView>(`/api/analyses/${id}`, { signal, cache: "no-store" })
}

type NullableNumber = number | null
type Counts = Record<string, NullableNumber>

export type FinalAssessment = {
  schemaVersion: string
  status: string
  identity: { analysisId: number; repository: string | null; branch: string | null; commitSha: string | null }
  scope: { discoveredFiles: NullableNumber; eligibleProductionFiles: NullableNumber }
  coverage: Record<string, Record<string, NullableNumber> | null>
  technicalDebt: {
    totalTdMinutes: NullableNumber
    projectNcloc: NullableNumber
    projectDebtRatio: NullableNumber
    baseRemediationMinutes: NullableNumber
    adjustedRemediationMinutes: NullableNumber
    filesWithAdjustedRemediation: NullableNumber
  }
  riskAndPriority: {
    priorityCounts: Counts | null
    evidenceStatusCounts: Counts | null
    modelStatusCounts: Counts | null
    interpretation: string | null
  }
  satd: {
    stageStatus: string | null
    totalComments: NullableNumber
    typeCounts: Counts | null
    averageConfidence: NullableNumber
  }
  architecture: {
    stageStatus: string | null
    dependencyEdges: NullableNumber
    filesInCycles: NullableNumber
    filesWithAdjustedRemediation: NullableNumber
    baseRemediationMinutes: NullableNumber
    adjustedRemediationMinutes: NullableNumber
  }
  forecast: {
    status: string | null
    count: NullableNumber
    forecasts: { modelVersion: string | null; status: string | null; horizon: NullableNumber; horizonUnit: string | null; unavailableReason: string | null }[] | null
  }
  limitations: string[] | null
  generatedAt: string | null
}

export type AnalysisResult = {
  analysis: AnalysisView
  schemaVersion: string | null
  assessmentStatus: string | null
  assessment: FinalAssessment | null
  createdAt: string | null
  updatedAt: string | null
}

export function getAnalysisResult(id: number, signal?: AbortSignal) {
  return apiRequest<AnalysisResult>(`/api/analyses/${id}/result`, { signal, cache: "no-store" })
}

export type FileSort = "priority" | "remediation" | "path"

export type AnalysisFile = {
  fileId: number
  path: string
  fileName: string | null
  language: string | null
  risk: {
    priority: string | null
    priorityStatus: string | null
    evidenceStatus: string | null
    modelStatus: string | null
    riskScore: number | null
    riskLevel: string | null
    priorityScore: number | null
    priorityRank: number | null
    modelVersion: string | null
    reason: string | null
  } | null
  remediation: { baseMinutes: number | null; adjustedMinutes: number | null } | null
  metrics: {
    git: { commits90d: number | null; linesAdded: number | null; linesDeleted: number | null; codeChurn: number | null; contributorsCount: number | null } | null
    sonar: { bugs: number | null; vulnerabilities: number | null; codeSmells: number | null; violations: number | null; sqaleIndex: number | null; ncloc: number | null; complexity: number | null; cognitiveComplexity: number | null; duplicatedLinesDensity: number | null } | null
    architecture: { incomingDependencies: number | null; outgoingDependencies: number | null; sccId: number | null; sccSize: number | null } | null
  } | null
}

export type AnalysisFilesPage = {
  analysisId: number
  page: number
  size: number
  totalElements: number
  totalPages: number
  sort: FileSort
  items: AnalysisFile[]
}

export function getAnalysisFiles(id: number, page: number, size: number, sort: FileSort, signal?: AbortSignal) {
  const query = new URLSearchParams({ page: String(page), size: String(size), sort })
  return apiRequest<AnalysisFilesPage>(`/api/analyses/${id}/files?${query}`, { signal, cache: "no-store" })
}

export type AnalysisFileDetail = {
  analysisId: number
  file: AnalysisFile
  gitDetails: {
    commitCount: number | null
    linesAdded: number | null
    linesDeleted: number | null
    codeChurn: number | null
    contributorsCount: number | null
    windowDays: number | null
    commits21d: number | null
    commits30d: number | null
    commits90d: number | null
    commits180d: number | null
  } | null
  sonarDetails: {
    bugs: number | null
    codeSmells: number | null
    violations: number | null
    sqaleIndex: number | null
    technicalDebtDensity: number | null
    ncloc: number | null
    lines: number | null
    commentLines: number | null
    complexity: number | null
    cognitiveComplexity: number | null
    duplicatedLinesDensity: number | null
  } | null
  architectureDetails: {
    incomingDependencies: number | null
    outgoingDependencies: number | null
    sccId: number | null
    sccSize: number | null
  } | null
  satdComments: {
    commentId: number
    lineStart: number | null
    lineEnd: number | null
    commentText: string | null
    satdType: string | null
    confidence: number | null
    modelVersion: string | null
  }[] | null
}

export function getAnalysisFile(id: number, fileId: number, signal?: AbortSignal) {
  return apiRequest<AnalysisFileDetail>(`/api/analyses/${id}/files/${fileId}`, { signal, cache: "no-store" })
}

export type AnalysisDependencies = {
  analysisId: number
  totalNodes: number
  totalEdges: number
  nodes: {
    fileId: number
    path: string
    fileName: string | null
    language: string | null
    sccId: number | null
    sccSize: number | null
  }[]
  edges: {
    dependencyId: number
    sourceFileId: number
    targetFileId: number
    dependencyCount: number
    dependencyTypes: string[] | null
    weight: number | null
    cyclic: boolean | null
    pointingUpwards: boolean | null
    sourceDeclarations: string[] | null
    targetDeclarations: string[] | null
    sourceKinds: string[] | null
    targetKinds: string[] | null
  }[]
}

export function getAnalysisDependencies(id: number, signal?: AbortSignal) {
  return apiRequest<AnalysisDependencies>(`/api/analyses/${id}/dependencies`, { signal, cache: "no-store" })
}

export const satdTypes = ["DESIGN", "REQUIREMENT", "DEFECT", "TEST", "DOCUMENTATION"] as const

export type AnalysisCommentsPage = {
  analysisId: number
  page: number
  size: number
  totalElements: number
  totalPages: number
  items: {
    commentId: number
    fileId: number
    path: string
    fileName: string | null
    lineStart: number | null
    lineEnd: number | null
    commentText: string | null
    satdType: string | null
    confidence: number | null
    modelVersion: string | null
  }[]
}

export function getAnalysisComments(id: number, page: number, size: number, fileId: number | null, type: string, signal?: AbortSignal) {
  const query = new URLSearchParams({ page: String(page), size: String(size) })
  if (fileId !== null) query.set("fileId", String(fileId))
  if (type) query.set("type", type)
  return apiRequest<AnalysisCommentsPage>(`/api/analyses/${id}/comments?${query}`, { signal, cache: "no-store" })
}

export type AnalysisDebtTrend = {
  analysisId: number
  unit: string | null
  currentSnapshot: { value: number | null; measuredAt: string | null; revision: string | null } | null
  historical: {
    status: string | null
    points: { analysisId: number; value: number | null; measuredAt: string | null; revision: string | null; revisionIndex: number | null }[] | null
  } | null
  forecasts: {
    status: string | null
    points: {
      horizonUnit: string | null
      horizon: number
      endpointRevisionIndex: number | null
      endpointUtc: string | null
      predictedValue: number | null
      predictedChange: number | null
      intervalLower: number | null
      intervalUpper: number | null
      status: string | null
      unavailableReason: string | null
      modelVersion: string | null
    }[] | null
  } | null
}

export function getAnalysisDebtTrend(id: number, signal?: AbortSignal) {
  return apiRequest<AnalysisDebtTrend>(`/api/analyses/${id}/debt-trend`, { signal, cache: "no-store" })
}

export function createAnalysis(request: AnalysisRequest, idempotencyKey: string, signal?: AbortSignal) {
  return apiRequest<AnalysisView>("/api/analyses", {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify(request),
    signal,
  })
}
