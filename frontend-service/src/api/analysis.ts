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

export function createAnalysis(request: AnalysisRequest, idempotencyKey: string, signal?: AbortSignal) {
  return apiRequest<AnalysisView>("/api/analyses", {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify(request),
    signal,
  })
}
