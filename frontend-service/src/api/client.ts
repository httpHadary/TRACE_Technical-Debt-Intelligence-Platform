const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "")
const stateChangingMethods = new Set(["POST", "PUT", "PATCH", "DELETE"])
const pendingRequests = new Set<AbortController>()

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly retryAfterSeconds?: number,
    readonly reauthorizeUrl?: string,
  ) {
    super(message)
    this.name = "ApiError"
  }
}

type ProblemDetails = {
  title?: unknown
  detail?: unknown
  reauthorizeUrl?: unknown
}

function csrfToken() {
  const prefix = "XSRF-TOKEN="
  const value = document.cookie
    .split(";")
    .map((cookie) => cookie.trim())
    .find((cookie) => cookie.startsWith(prefix))
    ?.slice(prefix.length)
  if (!value) return null
  try { return decodeURIComponent(value) }
  catch { return null }
}

function retryAfterSeconds(value: string | null) {
  if (!value) return undefined
  const seconds = Number(value)
  if (Number.isFinite(seconds) && seconds >= 0) return seconds
  const timestamp = Date.parse(value)
  return Number.isNaN(timestamp) ? undefined : Math.max(0, Math.ceil((timestamp - Date.now()) / 1000))
}

function safeReauthorizationUrl(value: string) {
  try {
    const url = new URL(value, apiBaseUrl || window.location.origin)
    const apiOrigin = apiBaseUrl ? new URL(apiBaseUrl, window.location.origin).origin : window.location.origin
    if ((url.origin === window.location.origin || url.origin === apiOrigin) && url.pathname === "/oauth2/authorization/github")
      return url.href
  } catch {}
  return undefined
}

function safeMessage(status: number, path: string) {
  switch (status) {
    case 400: return "The request is invalid. Review the repository details and try again."
    case 401: return "Your GitHub session is missing or expired. Sign in again."
    case 403: return "GitHub denied access to this repository or operation."
    case 404: return path === "/logout"
      ? "The backend logout endpoint was not found. Check the same-origin proxy configuration."
      : path.startsWith("/api/repos")
        ? "The requested repository resource was not found."
        : "The requested resource was not found."
    case 409: return "The repository changed while this request was running. Refresh and try again."
    case 422: return "GitHub returned too many repositories to list. Narrow the owner filter and try again."
    case 429: return "GitHub rate limit reached. Wait before trying again."
    case 502: return "The backend or an upstream service is temporarily unavailable. Try again later."
    case 504: return "GitHub did not respond in time. Try again later."
    default: return status >= 500 ? "TRACE could not complete the request. Try again later." : "The request could not be completed."
  }
}

async function parseBody(response: Response): Promise<unknown> {
  if (response.status === 204) return undefined
  const contentType = response.headers.get("content-type")?.toLowerCase() ?? ""
  if (!contentType.includes("json")) return undefined
  try {
    return await response.json()
  } catch {
    return undefined
  }
}

export async function apiRequest<T>(path: string, init: RequestInit = {}, options: { allowEmpty?: boolean; allowRedirect?: boolean } = {}): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase()
  const requestPath = path.startsWith("/") ? path : `/${path}`
  const headers = new Headers(init.headers)
  headers.set("Accept", "application/json")
  if (init.body !== undefined && init.body !== null && !headers.has("Content-Type"))
    headers.set("Content-Type", "application/json")

  if (stateChangingMethods.has(method)) {
    const token = csrfToken()
    if (!token) throw new ApiError("The session security token is unavailable. Refresh the page or sign in again.", 403)
    headers.set("X-XSRF-TOKEN", token)
  }

  let response: Response
  const controller = new AbortController()
  const upstreamSignal = init.signal
  const abortFromUpstream = () => controller.abort(upstreamSignal?.reason)
  if (upstreamSignal?.aborted) abortFromUpstream()
  else upstreamSignal?.addEventListener("abort", abortFromUpstream, { once: true })
  pendingRequests.add(controller)
  try {
    response = await fetch(`${apiBaseUrl}${requestPath}`, {
      ...init,
      method,
      headers,
      signal: controller.signal,
      credentials: "include",
      redirect: options.allowRedirect ? "manual" : init.redirect,
    })
  } catch (failure) {
    if (failure instanceof DOMException && failure.name === "AbortError") throw failure
    throw new ApiError("TRACE could not reach the backend. Check the connection and try again.", 0)
  } finally {
    pendingRequests.delete(controller)
    upstreamSignal?.removeEventListener("abort", abortFromUpstream)
  }

  const redirected = options.allowRedirect && (
    response.type === "opaqueredirect" || (response.status >= 300 && response.status < 400)
  )
  if (redirected) return undefined as T

  const body = await parseBody(response)
  if (!response.ok) {
    if (response.status === 401) window.dispatchEvent(new Event("td360:session-expired"))
    const details = body && typeof body === "object" ? body as ProblemDetails : undefined
    const reauthorizeUrl = typeof details?.reauthorizeUrl === "string"
      ? safeReauthorizationUrl(details.reauthorizeUrl)
      : undefined
    if (response.status === 401 && reauthorizeUrl) window.location.assign(reauthorizeUrl)
    const retryAfter = retryAfterSeconds(response.headers.get("Retry-After"))
    throw new ApiError(
      response.status === 429 && retryAfter !== undefined
        ? `${safeMessage(response.status, requestPath)} Retry in about ${retryAfter} seconds.`
        : safeMessage(response.status, requestPath),
      response.status,
      retryAfter,
      reauthorizeUrl,
    )
  }
  if (!options.allowEmpty && (body === undefined || body === null))
    throw new ApiError("The backend returned an unexpected response. Try again later.", response.status)
  return body as T
}

export function abortPendingApiRequests() {
  pendingRequests.forEach((controller) => controller.abort())
  pendingRequests.clear()
}

export function isRequestAborted(failure: unknown) {
  return failure instanceof DOMException && failure.name === "AbortError"
}

export function startGitHubLogin() {
  window.location.assign(`${apiBaseUrl}/oauth2/authorization/github`)
}

export async function refreshCsrfToken(signal?: AbortSignal) {
  try {
    const response = await fetch(`${apiBaseUrl}/api/me`, {
      headers: { Accept: "application/json" },
      credentials: "include",
      cache: "no-store",
      signal,
    })
    if (response.status >= 500)
      throw new ApiError("The backend could not prepare a secure logout. Try again.", response.status)
  } catch (failure) {
    if (failure instanceof DOMException && failure.name === "AbortError") throw failure
    if (failure instanceof ApiError) throw failure
    throw new ApiError("TRACE could not reach the backend to log out. Check the connection and try again.", 0)
  }
  if (!csrfToken())
    throw new ApiError("The security token is unavailable. Refresh the page and try again.", 403)
}

export function apiBase() {
  return apiBaseUrl
}
