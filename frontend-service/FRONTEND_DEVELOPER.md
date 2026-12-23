# TRACE Frontend Developer Guide

## Canonical application

The React application lives in `frontend-service/`. The former `frontend/` directory is retained unchanged as the source of the merged UI work; root Docker Compose, local startup, and current frontend documentation point to `frontend-service/`.

The app uses React 19, TypeScript, Vite 8, React Router, Tailwind CSS v4, Lucide React, and Three.js. Node.js 22 and pnpm 10.34.3 are declared by the frontend toolchain. `src/App.tsx` owns hash-based routes, `src/Shell.tsx` owns the application shell, and `src/api/` contains the shared HTTP client and Track A endpoint services.

## Local workflow

The Vite server is only the frontend. The `/api`, OAuth, callback, and logout proxy routes require the backend and its Compose dependencies to be running first. From the repository root, start the backend stack in one PowerShell window:

```powershell
docker compose up -d backend-service
docker compose ps
```

Wait until `backend-service` and its `ai-service` and `data-service` dependencies are running/healthy. The GitHub sign-in route should return an HTTP redirect (302); `/api/me` returns 401 until a user signs in. These are expected responses, not startup failures.

Then start the frontend in a second PowerShell window:

```powershell
cd frontend-service
corepack pnpm install --frozen-lockfile
corepack pnpm dev --host localhost
```

Open `http://localhost:5173/` (not `http://127.0.0.1:5173/`) so the browser origin matches the default backend `FRONTEND_URL`. If you intentionally use the numeric loopback address instead, configure `FRONTEND_URL` and `CORS_ALLOWED_ORIGINS` to that same origin and restart the backend.

Verify the Vite proxy can reach the backend:

```powershell
curl.exe -sS -o NUL -w "`n/api/me: %{http_code}`n" http://localhost:5173/api/me
curl.exe -sS -o NUL -w "/oauth2/authorization/github: %{http_code}`n" http://localhost:5173/oauth2/authorization/github
```

Expected statuses are `401` for `/api/me` while signed out and `302` for the GitHub authorization route. A Vite `ECONNREFUSED 127.0.0.1:8080` means the backend is not reachable; starting `pnpm dev` does not start the backend. To stop the local API dependencies after development, run `docker compose stop backend-service ai-service data-service postgres` from the repository root.

Run frontend validation from `frontend-service/`:

```powershell
corepack pnpm typecheck
corepack pnpm build
```

The root `.env` is read through Vite's `envDir` setting. Keep it ignored and do not put credentials in `VITE_` variables. With the default blank `VITE_API_BASE_URL`, Vite proxies API, OAuth, callback, and logout paths to a backend listening at `http://localhost:8080`.

## Integration boundaries

Track A uses Spring Boot session authentication, `/api/me`, GitHub repository and organization endpoints, branch/commit browsing, and explicit repository synchronization. See [INTEGRATION.md](INTEGRATION.md) for exact endpoint contracts, CSRF, errors, and Compose behavior.

Analysis lifecycle, assessment, assistant, debt-detail, and remediation screens remain separate prototype/Track B work. Do not describe sample data or local prototype state as a completed live backend operation. Keep GitHub access tokens and backend credentials out of the browser and source tree.

## Validation and limitations

The package defines `typecheck`, `build`, and `format`; no automated test or lint script is configured. Vite currently emits a bundle-size advisory for the main JavaScript chunk exceeding 500 kB after minification. Docker validation must be performed on a machine with Docker Engine and Compose available.
