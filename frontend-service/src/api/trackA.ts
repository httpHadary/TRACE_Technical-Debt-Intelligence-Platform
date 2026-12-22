import { apiRequest } from "./client"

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

export async function getCurrentUser(signal?: AbortSignal) {
  return apiRequest<CurrentUser>("/api/me", { signal })
}

export async function getRepositories(owner?: string, signal?: AbortSignal) {
  const query = owner ? `?${new URLSearchParams({ owner })}` : ""
  return apiRequest<GitHubRepository[]>(`/api/repos${query}`, { signal })
}

export async function getOrganizations(signal?: AbortSignal) {
  return apiRequest<Organization[]>("/api/orgs", { signal })
}

export async function getRepository(owner: string, repo: string, signal?: AbortSignal) {
  return apiRequest<RepositoryDetails>(`/api/repos/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}`, { signal })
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
  await apiRequest<void>("/logout", { method: "POST", signal }, { allowEmpty: true })
}
