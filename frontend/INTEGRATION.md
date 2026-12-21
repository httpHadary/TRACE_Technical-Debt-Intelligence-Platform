# TechDebt360 service boundary

The existing reference evidence remains browsable. No browser action manufactures
authentication, analysis completion, a code patch, a commit or verified improvement.
The optional assistance and controlled-write UX does not replace the baseline's
deterministic pipeline. Controlled writes extend the baseline's future-work scope
as requested; they are not implemented backend capabilities.

## Deployment

`VITE_SERVICE_ENABLED=true` enables calls to a same-origin `/api` service.
Keep it unset until that service exists. This flag is not an authorization control.
Do not put GitHub or AI secrets in Vite environment variables or browser storage.

Expected server contracts:

- `POST /api/auth/github/start`: return an HTTPS GitHub authorization URL.
  Validate OAuth state, use PKCE where supported, exchange credentials server-side,
  set a secure HttpOnly session cookie and return to `/#/app/repositories`.
- `GET /api/auth/session`: return `{ authenticated: boolean }`.
- `POST /api/auth/logout`: invalidate the server session.
- `POST /api/assistant/messages`: accept messages and repository/branch/snapshot,
  debt/evidence/architecture/remediation context. Return `answer` and nonempty
  `references`; validate references against authorized evidence. AI output is
  interpretation, not an assessment or permission to perform writes.
- `POST /api/remediation/:debtId/{propose,apply,pull-request,reanalyze,verify}`:
  return the canonical `Proposal` record defined in `src/Prototype.tsx`, including
  repository, base commit, revision, diff, affected files and timestamped actor events.
  Generation must use actual accessible source; incomplete records are rejected.

Use a GitHub App installed on explicitly selected repositories: metadata and
contents read access for source/history; contents write access only for approved
remediation; Pull Requests write access only where enabled. No broad account scope.

## Required server enforcement

The browser review state is a local working record, **not** a trusted approval.
Persist and authenticate review/approval server-side before enabling write endpoints.
Verify actor, repository access, proposal revision, exact diff digest and base SHA.
Reject stale approvals, protected/default branch writes and concurrent revisions.
Use idempotency for branch/commit/PR operations. Never accept a client-supplied
`Applied` or `Verified` state as proof. Serialize canonical lifecycle events:

Suggested → Reviewed → Approved → Applying → Applied → Re-analysis →
Verification → Verified.

Rejected, Changes requested, Apply failed, Re-analysis failed and Not improved
are distinct outcomes. Store proposal revisions, actor, reason, branch, commit,
PR and analysis snapshot identifiers together. Application succeeds only after
GitHub confirms the commit. Verification requires deterministic evidence from that
exact resulting revision with comparable scope; failed runs preserve prior evidence.

The current analysis monitor deliberately reports Unavailable rather than creating
an analysis job. Repository ingestion, authenticated repository lists and live
file contents also require backend implementation. The existing file graph is
snapshot exploration, not a newly implemented source-code browser.

Conversation export downloads a real Markdown document locally. It is not a PDF
exporter, published sharing service, or confirmation that an AI provider responded.
