import { abortPendingApiRequests, apiBase, apiRequest, ApiError, refreshCsrfToken } from "./client"

export type CurrentUser = {
  id: number | null
  login: string | null
  name: string | null
  avatarUrl: string | null
  profileUrl: string | null
  type: string | null
  email: string | null
  bio: string | null
  company: string | null
  location: string | null
  blog: string | null
  publicRepos: number | null
  followers: number | null
  following: number | null
  createdAt: string | null
}

export type RepositoryOwner = {
  id: number | null
  login: string
  htmlUrl: string | null
  type: string | null
}

export type RepositoryPermissions = {
  admin: boolean | null
  push: boolean | null
  pull: boolean | null
}

export type GitHubRepository = {
  id: number
  name: string
  fullName: string
  description: string | null
  htmlUrl: string
  cloneUrl: string
  sshUrl: string
  isPrivate: boolean | null
  fork: boolean | null
  archived: boolean | null
  language: string | null
  topics: string[] | null
  stars: number | null
  forks: number | null
  openIssues: number | null
  defaultBranch: string | null
  visibility: string | null
  createdAt: string | null
  updatedAt: string | null
  pushedAt: string | null
  owner: RepositoryOwner | null
  permissions: RepositoryPermissions | null
}

export type Organization = {
  id: number
  login: string
  description: string | null
  avatarUrl: string | null
}

export type RepositoryDetails = {
  repo: GitHubRepository
  languages: Record<string, number> | null
}

export type BranchSummary = {
  name: string
  isProtected: boolean
  headSha: string | null
}

export type CommitInfo = {
  sha: string
  message: string | null
  authorName: string | null
  authorLogin: string | null
  authorAvatarUrl: string | null
  date: string | null
  url: string | null
  parents: string[] | null
  additions: number | null
  deletions: number | null
  filesChanged: number | null
}

export type PageResult<T> = {
  items: T[]
  page: number
  perPage: number
  hasNext: boolean
}

export type BranchDetails = {
  repository: string
  name: string
  isProtected: boolean
  isDefault: boolean
  defaultBranch: string | null
  head: CommitInfo | null
  aheadOfDefault: number | null
  behindDefault: number | null
  recentCommits: CommitInfo[] | null
}

export type SyncAllResult = {
  repositoriesSynced: number
  accessLinksRemoved: number
}

export type SyncRepositoryResult = {
  repositoryId: number
  fullName: string
  languages: string[]
}

type RepositoryPayload = Partial<GitHubRepository> & Record<string, unknown>

function normalizeRepository(value: unknown): GitHubRepository {
  if (!value || typeof value !== "object")
    throw new Error("The backend returned an invalid repository response.")

  const payload = value as RepositoryPayload
  const owner = payload.owner && typeof payload.owner === "object"
    ? payload.owner as Record<string, unknown>
    : null
  const repository = {
    ...payload,
    fullName: payload.fullName ?? payload.full_name,
    htmlUrl: payload.htmlUrl ?? payload.html_url,
    cloneUrl: payload.cloneUrl ?? payload.clone_url,
    sshUrl: payload.sshUrl ?? payload.ssh_url,
    isPrivate: payload.isPrivate ?? payload.private,
    stars: payload.stars ?? payload.stargazers_count,
    forks: payload.forks ?? payload.forks_count,
    openIssues: payload.openIssues ?? payload.open_issues_count,
    defaultBranch: payload.defaultBranch ?? payload.default_branch,
    createdAt: payload.createdAt ?? payload.created_at,
    updatedAt: payload.updatedAt ?? payload.updated_at,
    pushedAt: payload.pushedAt ?? payload.pushed_at,
    owner: owner ? {
      ...owner,
      htmlUrl: owner.htmlUrl ?? owner.html_url,
    } : null,
  }

  if (typeof repository.id !== "number" || typeof repository.name !== "string" ||
      typeof repository.fullName !== "string")
    throw new Error("The backend returned an incomplete repository response.")

  return repository as GitHubRepository
}

export async function getCurrentUser(signal?: AbortSignal) {
  return apiRequest<CurrentUser>("/api/me", { signal })
}

export async function getRepositories(owner?: string, signal?: AbortSignal) {
  const query = owner ? `?${new URLSearchParams({ owner })}` : ""
  const repositories = await apiRequest<unknown>(`/api/repos${query}`, { signal })
  if (!Array.isArray(repositories))
    throw new Error("The backend returned an invalid repository list.")
  return repositories.map(normalizeRepository)
}

export async function getOrganizations(signal?: AbortSignal) {
  return apiRequest<Organization[]>("/api/orgs", { signal })
}

export async function getRepository(owner: string, repo: string, signal?: AbortSignal) {
  const details = await apiRequest<unknown>(`/api/repos/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}`, { signal })
  if (!details || typeof details !== "object" || !("repo" in details))
    throw new Error("The backend returned invalid repository details.")
  const payload = details as { repo: unknown; languages?: Record<string, number> | null }
  return { repo: normalizeRepository(payload.repo), languages: payload.languages ?? null } satisfies RepositoryDetails
}

export async function getBranches(owner: string, repo: string, page = 1, perPage = 30, signal?: AbortSignal) {
  const query = new URLSearchParams({ page: String(page), perPage: String(perPage) })
  return apiRequest<PageResult<BranchSummary>>(`/api/repos/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/branches?${query}`, { signal })
}

export async function getBranch(owner: string, repo: string, name: string, signal?: AbortSignal) {
  const query = new URLSearchParams({ name })
  return apiRequest<BranchDetails>(`/api/repos/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/branch?${query}`, { signal })
}

export async function getCommits(owner: string, repo: string, branch: string, page = 1, perPage = 30, signal?: AbortSignal) {
  const query = new URLSearchParams({ branch, page: String(page), perPage: String(perPage) })
  return apiRequest<PageResult<CommitInfo>>(`/api/repos/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/commits?${query}`, { signal })
}

export async function getCommit(owner: string, repo: string, sha: string, signal?: AbortSignal) {
  return apiRequest<CommitInfo>(`/api/repos/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/commits/${encodeURIComponent(sha)}`, { signal })
}

export async function syncAllRepositories(signal?: AbortSignal) {
  return apiRequest<SyncAllResult>("/api/repos/sync", { method: "POST", signal })
}

export async function syncRepository(owner: string, repo: string, signal?: AbortSignal) {
  return apiRequest<SyncRepositoryResult>(`/api/repos/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/sync`, { method: "POST", signal })
}

export async function logoutSession(signal?: AbortSignal) {
  abortPendingApiRequests()
  if (!document.cookie.split(";").some((cookie) => cookie.trim().startsWith("XSRF-TOKEN=")))
    await refreshCsrfToken(signal)
  try {
    await apiRequest<void>("/logout", { method: "POST", signal }, { allowEmpty: true, allowRedirect: true })
  } catch (failure) {
    if (!(failure instanceof ApiError) || failure.status !== 403) throw failure
    await refreshCsrfToken(signal)
    await apiRequest<void>("/logout", { method: "POST", signal }, { allowEmpty: true, allowRedirect: true })
  }

  let sessionResponse: Response
  try {
    sessionResponse = await fetch(`${apiBase()}/api/me`, {
      headers: { Accept: "application/json" },
      credentials: "include",
      cache: "no-store",
      signal,
    })
  } catch (failure) {
    if (failure instanceof DOMException && failure.name === "AbortError") throw failure
    throw new ApiError("Logout was sent, but TRACE could not verify that the session ended. Retry.", 0)
  }
  if (sessionResponse.status !== 401)
    throw new ApiError("The backend did not confirm that the GitHub session ended. Retry logout.", sessionResponse.status)
  abortPendingApiRequests()
}
