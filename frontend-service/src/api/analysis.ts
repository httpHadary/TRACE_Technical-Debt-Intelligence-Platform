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

export function createAnalysis(request: AnalysisRequest, idempotencyKey: string, signal?: AbortSignal) {
  return apiRequest<AnalysisView>("/api/analyses", {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify(request),
    signal,
  })
}
