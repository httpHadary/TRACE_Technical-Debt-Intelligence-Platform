# TRACE Front-End Developer Work

## Responsibilities and scope

This front-end work owns the React application under `frontend/`: its routes, screens, shared UI, client-side prototype state, styling, and browser-side service boundary. Backend services, OAuth credentials, repository permissions, and server-side analysis are outside this front-end implementation.

The application contains repository, analysis, architecture, history, assistant, and remediation UI. Some workflows use sample data or local prototype state. Their presence in the UI does not mean a live backend operation has occurred.

## Architecture and folder structure

```text
frontend/
|-- index.html                 # Vite HTML shell
|-- package.json               # Scripts and frontend dependencies
|-- pnpm-lock.yaml             # Locked dependency graph
|-- tsconfig.json              # Strict TypeScript settings and @/* alias
|-- vite.config.ts             # React, Tailwind, and Vite alias configuration
|-- INTEGRATION.md             # Frontend service contract and integration notes
|-- plans/                     # Frontend/product-flow plans retained from export
`-- src/
    |-- main.tsx               # React entrypoint and global CSS import
    |-- App.tsx                # Hash-based route table
    |-- Shell.tsx              # Application shell
    |-- pages/                 # Route-level screens
    |-- *.tsx                  # Shared screens and components
    |-- *.ts                   # Data, workflow, and presentation logic
    `-- imports/               # Retained exported PDF source assets
```

`src/App.tsx` uses `createHashRouter` from `react-router`. `src/main.tsx` mounts the app and imports `src/index.css`. Vite and TypeScript both map `@/` to `src/`. Tailwind CSS v4 is loaded through `@tailwindcss/vite` and the CSS entrypoint; this setup does not require separate PostCSS or Tailwind configuration files.

## Technologies and tools

- React 19 and React DOM 19
- TypeScript `^5.7.0` with strict checking (lockfile currently resolves 5.9.3)
- Vite 8 and `@vitejs/plugin-react`
- pnpm 10.34.3, pinned in `package.json`; Node 22 and pnpm are listed in `.mise.toml`
- Tailwind CSS v4 with `@tailwindcss/vite`
- React Router, Lucide React, and Three.js
- Oxfmt is available through the `format` script

## Setup and startup

Run these commands from the repository root on a machine with Node 22 and Corepack available:

```sh
cd frontend
corepack pnpm install --frozen-lockfile
corepack pnpm dev
```

Vite prints its local URL after startup. Other available commands, run from `frontend/`, are:

```sh
corepack pnpm typecheck
corepack pnpm build
corepack pnpm preview
corepack pnpm format
```

There is no root `package.json`; run frontend scripts from `frontend/` so npm or pnpm uses the frontend manifest and its local Vite binary.

## Implemented frontend work

- Relocated the complete exported `src/` tree and frontend build configuration into `frontend/` while retaining its internal structure and PDF assets.
- Replaced Figma Make-only Vite hooks with the React and Tailwind Vite plugins, preserving the source alias.
- Updated the static HTML title and description for TRACE and retained its no-index metadata. Removed the prototype inline favicon until approved TRACE artwork is available.
- Added the pnpm version declaration and a TypeScript type-check script.
- Renamed the diff viewer module to `CodeDiffView.tsx` to avoid its case-insensitive filename collision with the `codeDiff.ts` utility, and fixed the corresponding import.
- Guarded an optional repository commit count so strict TypeScript checking succeeds.
- Added frontend dependency/build ignores and documented contributor setup in the root README.
- Updated user-facing frontend names and brand messaging to TRACE, added the primary and supporting slogans, and kept the existing Figma color palette unchanged.
- Added focused TRACE brand guidelines and documented the provisional Figma mark and approved asset location.

The routes and UI are implemented client-side. Sample repository data and local prototype state remain part of the application; they are not proof of server-side analysis or GitHub writes.

## Integration points and API dependencies

`src/integration.ts` sends same-origin requests under `/api/` only when `VITE_SERVICE_ENABLED` is set to `"true"`. The integration guide describes expected authentication, session, assistant, and remediation service contracts. These contracts are dependencies for future live integration, not evidence that those endpoints are deployed or available.

The browser must not contain GitHub or AI credentials. The app currently has no verified live backend connection in this repository state. Keep `VITE_SERVICE_ENABLED` unset until a compatible server is available and its behavior is tested.

## Validation performed

After installing from the frozen pnpm lockfile, the following checks passed:

- `corepack pnpm typecheck`
- `corepack pnpm build`
- Vite development server startup; the latest follow-up served `http://localhost:5173/`, and `GET /` returned HTTP 200
- `git diff --check`

The latest focused brand update was also validated with `corepack pnpm install --frozen-lockfile`, `corepack pnpm typecheck`, `corepack pnpm build`, and `git diff --check`. No test or lint scripts are configured.

The production build reports a roughly 1.19 MB main JavaScript chunk and a Vite advisory to consider code splitting. The app builds successfully; no code-splitting changes were made as part of relocation.

## Remaining work and limitations

- No unit/component test runner or tests are configured in the export.
- No lint script or lint configuration is configured; Oxfmt provides formatting only.
- Verify and implement live API integration when the compatible backend endpoints are available. Do not present prototype-only behavior as a completed server operation.
- Consider code splitting if initial bundle size becomes a performance concern.
