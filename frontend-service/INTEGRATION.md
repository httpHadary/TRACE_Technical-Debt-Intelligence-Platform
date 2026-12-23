# TRACE frontend API integration

The canonical React/Vite application is in `frontend-service/`. Track A uses the Spring Boot backend's server-side GitHub OAuth session, authenticated repository APIs, and explicit repository synchronization. GitHub credentials are never sent to or stored by the browser.

## Environment and startup

Docker Compose reads the root `.env`. The required server-side variable names and local defaults are documented in the root `.env.example`; keep real values only in the ignored root `.env` or a secret manager. The local GitHub OAuth callback is `http://localhost:8080/login/oauth2/code/github`; it must exactly match the callback URL registered for the GitHub OAuth App. Override it with `GITHUB_OAUTH_REDIRECT_URI` when the registered callback differs. `VITE_API_BASE_URL` is safe to expose to the browser and is blank for the supported same-origin proxy setup. `VITE_SERVICE_ENABLED` defaults to `true`; set it to `false` only for explicitly using prototype/demo behavior. Do not put credentials in any `VITE_` variable.

The root Compose frontend build context is `frontend-service/`. Nginx proxies `/api/`, `/oauth2/`, `/login/oauth2/`, and `/logout` to `backend-service:8080`, which keeps session and CSRF cookies same-origin in the browser. The backend currently registers CORS only for `/api/**`; direct cross-origin logout would not be covered, so use the same-origin proxy or update the backend CORS scope before using a direct cross-origin API base. `FRONTEND_URL` and `CORS_ALLOWED_ORIGINS` must match the browser-facing frontend URL for the selected deployment.

Run locally with the backend already available at `http://localhost:8080`:

```powershell
cd frontend-service
corepack pnpm install --frozen-lockfile
corepack pnpm dev
corepack pnpm typecheck
corepack pnpm build
```

The Vite dev server proxies backend paths to `http://localhost:8080`. Use `http://localhost:5173` as the browser origin so it matches the default `FRONTEND_URL`. To validate and start the Compose stack from the repository root:

```powershell
docker compose build
docker compose up
```

## Authentication and CSRF

- Start login with a top-level browser navigation to `GET /oauth2/authorization/github`. OAuth callback, client secret, authorized-client storage, and session creation remain server-side.
- After the backend redirects to `FRONTEND_URL`, the frontend checks `GET /api/me`; a valid session opens `/app/repositories` and loads the authenticated account's GitHub repositories. Keep the browser on the configured `localhost` origin throughout the flow.
- After returning to TRACE, load the nullable profile contract from `GET /api/me`. A `401` means there is no valid session; the UI does not retry it.
- Send `credentials: "include"` on API requests. Never read, copy, or persist the session cookie or GitHub access token.
- Before `POST`, `PUT`, `PATCH`, or `DELETE`, read the URL-decoded `XSRF-TOKEN` cookie and send its value as `X-XSRF-TOKEN`. If missing, fail safely instead of inventing a token. The initial authenticated `GET /api/me` causes Spring Security to issue the CSRF cookie.
- Logout is `POST /logout`, not an `/api` route. It is credentialed and CSRF-protected; the client refreshes a missing CSRF cookie, retries one rejected token, confirms the session ended through `GET /api/me` returning `401`, aborts pending API requests, and only then clears local state.

## Track A endpoints

| Operation | Endpoint | Response/behavior |
| --- | --- | --- |
| Current user | `GET /api/me` | Nullable GitHub profile fields. |
| Accessible repositories | `GET /api/repos` | JSON array; no frontend pagination. Repository objects are normalized from GitHub's snake_case field names into the frontend camelCase model. |
| Filter repositories | `GET /api/repos?owner={login}` | Owner login is URL-encoded. |
| Organizations | `GET /api/orgs` | Use each organization `login` as the repository owner filter. |
| Repository details | `GET /api/repos/{owner}/{repo}` | `{ repo, languages }`; language values are byte counts. |
| Branch page | `GET /api/repos/{owner}/{repo}/branches?page={page}&perPage={perPage}` | `{ items, page, perPage, hasNext }`. |
| Branch details | `GET /api/repos/{owner}/{repo}/branch?name={branch}` | Branch names are query-encoded because they may contain `/`. |
| Commit page | `GET /api/repos/{owner}/{repo}/commits?branch={branch}&page={page}&perPage={perPage}` | `{ items, page, perPage, hasNext }`. |
| Commit details | `GET /api/repos/{owner}/{repo}/commits/{sha}` | Full change statistics; list statistics can be null. |
| Synchronize all | `POST /api/repos/sync` | No body; returns `repositoriesSynced` and `accessLinksRemoved`. |
| Synchronize one | `POST /api/repos/{owner}/{repo}/sync` | Returns `repositoryId`, `fullName`, and `languages`. |

Synchronization is explicit, never a side effect of browsing. Disable duplicate submissions while a sync is pending and show success only after the backend confirms it. There is no progress stream or polling job ID.

## Analysis status

The Analysis navigation entry and repository-level Analysis / Configure Analysis controls remain visible but disabled. The existing frontend prototype targets `/api/analysis/runs`, while the backend controller is rooted at `/api/analyses`; no live analysis workflow is enabled until the request and response contracts are reconciled. The UI does not fabricate completed runs or results.

## Errors and boundaries

The shared client parses JSON and RFC 9457 Problem Details when available, but bases behavior on HTTP status even for empty/non-JSON responses. It maps `400`, `401`, `403`, `404`, `409`, `422`, `429`, `502`, and `504` to user-safe messages; rate limits expose `Retry-After` as a wait hint. Server detail, stack traces, and credentials are not displayed. A `401` clears in-memory session state; it is not automatically retried.

Repository browsing and synchronization are integrated in Track A. Analysis lifecycle, assessments, file findings, dependency graph, SATD, debt trend, assistant, and remediation APIs remain Track B or prototype behavior and are not claimed as live backend functionality here.
