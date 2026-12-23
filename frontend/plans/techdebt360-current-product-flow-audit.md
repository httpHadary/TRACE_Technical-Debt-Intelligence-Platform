# TechDebt360 Current-State Product-Flow Audit Plan

## Objective

Produce an analysis-only specification of the current TechDebt360 Figma Make prototype that an external software engineer and UX/product reviewer can use without screenshots. The final document will reconstruct the product exactly as implemented, compare it with the attached **TechDebt360 — Project Description & Requirements Baseline**, and explicitly answer whether the current experience provides a coherent, trustworthy path from debt discovery through human-reviewed remediation, re-analysis, verification, and history.

No project source, UI, routes, data, or behavior will be changed. The only output will be the audit document.

## Source of Truth and Evidence Order

Use the following evidence hierarchy:

1. **Current source implementation** for what exists, what is reachable, what labels/actions/states are shown, and what behavior occurs.
2. **Current runtime behavior**, where practical, to confirm state transitions, dialogs, navigation, and persistence without changing source or starting another server.
3. **Attached requirements PDF** (`Final TechDebt Documentation.pdf`) for intended MVP requirements, optional/stretch boundaries, actors, core workflow, use cases, functional requirements, non-functional expectations, evaluation criteria, and the worked end-to-end pipeline.
4. **Background supplied by the user** only as context; do not let prior descriptions override contradictory current code.

When implementation and documentation differ, report the difference rather than reconciling it by assumption.

## Grounded Repository Scope

### Route inventory to audit

Audit every declared hash route and redirect in `src/App.tsx`:

- Public: `/`, `/login`, `/cli`, `/guide`
- App shell: `/app` redirect, `/app/repositories`, `/app/repositories/:name`, `/app/configure`, `/app/monitor`, `/app/overview`, `/app/hotspots`, `/app/backlog`, `/app/debt/:id`, `/app/evidence`, `/app/architecture`, `/app/files`, `/app/evolution`, `/app/outlook`, `/app/compare`, `/app/remediation`, `/app/history`, `/app/history/:id`, `/app/ai`, `/app/ai/:id`, `/app/activity`, `/app/settings`, `/app/cli`, `/app/states`
- App and global wildcard redirects

### Components and behavior sources to inspect

- Routing and shells: `src/App.tsx`, `src/Shell.tsx`
- Prototype state and controls: `src/Prototype.tsx`, `src/PrototypeControls.tsx`
- Public/auth/landing: `src/pages/Public.tsx`, `src/Hero.tsx`, `src/HeroBridge.tsx`
- Repository setup and analysis execution: `src/pages/Repos.tsx`
- Overview, hotspots, backlog, debt detail, evidence: `src/pages/Insight.tsx`
- Architecture and file exploration: `src/pages/Arch.tsx`, `src/ArchitectureScene.tsx`, `src/viz.tsx`
- Remediation and future outlook: `src/pages/Remediation.tsx`, `src/Intelligence.tsx`
- Evolution, comparison, history, AI records, activity: `src/pages/History.tsx`
- Settings, CLI, guide, state gallery: `src/pages/Misc.tsx`
- Shared labels and presentation behavior: `src/ui.tsx`
- Sample domain data: `src/data.ts`

### Requirements source to extract

From the attached 40-page baseline, capture and cite conceptually:

- Agreed MVP versus optional/stretch/future scope
- Actors/personas and system boundary
- Core system workflow and use cases
- Functional requirements for GitHub repository connection/management, Git history mining, SonarQube Community Build ingestion, architecture analysis, optional SATD, evidence normalization/aggregation, assessment, risk/impact/effort, prioritization, backlog, remediation tracking, re-analysis, snapshots, comparisons, and evolution
- Explainability, traceability, reproducibility, human control, and scientific defensibility expectations
- Worked pipeline from repository selection to historical comparison
- The explicit status of AI, prediction, automated refactoring, and advanced ROI as optional/stretch rather than MVP commitments

## Classification Rules

Apply one of these labels to every material behavior claim:

- **IMPLEMENTED** — executable client-side behavior exists in the current source and is reachable in the current route/interaction flow.
- **SIMULATED** — executable prototype behavior exists, but uses static/sample/local state rather than a real backend, GitHub, SonarQube, AI model, code modification, analysis engine, or verification service.
- **VISUAL ONLY** — the UI presents a control, state, result, preview, or example, but there is no meaningful corresponding behavior beyond display or local selection.
- **UNCLEAR** — the inspected implementation does not provide enough evidence to classify confidently.

Add a separate **requirements coverage status** where needed:

- **EXISTS**
- **PARTIALLY EXISTS**
- **MISSING**
- **UNCLEAR**
- **MISLEADING**

Do not use **IMPLEMENTED** as shorthand for production integration. For example, a sessionStorage transition is “IMPLEMENTED client behavior” and “SIMULATED product capability.” State both dimensions when useful.

## Audit Method

### 1. Build a complete interaction inventory

For each route/component, record:

- Screen/page name and route
- Purpose and user goal
- Entry points, including sidebar, header, contextual links, direct links, redirects, search palette, and query parameters
- Main and secondary actions
- Displayed engineering information and provenance labels
- Previous and next reachable destinations
- Local component state, query-parameter state, and shared prototype state dependencies
- Empty, loading, success, partial-success, failure, offline, unauthorized, and first-time states
- Modal/dialog/drawer/overlay behavior
- Disabled controls, no-op controls, and controls that only alter visual state
- Simulated timing, hard-coded/sample data, local persistence, and missing integrations

Distinguish actual domain pages from `/app/states`, which is a component/state showcase and must not be mistaken for globally wired error handling.

### 2. Reconstruct navigation and state machines

Create two complementary maps:

- **Route/navigation tree:** all actual paths from landing/authentication through repository and analysis areas, including alternate entries and cross-links.
- **State-transition map:** shared prototype transitions in `sessionStorage`, especially authentication, removed repositories, analysis configuration/runs, remediation plan states, AI proposal revisions, proposal review events, application, re-analysis, and verification.

Document guards and their absence. Explicitly note routes that remain directly reachable without authentication, redirects, invalid identifier fallbacks, and query-string-driven context.

### 3. Trace the repository-analysis lifecycle

Follow the actual flow and record trigger, action, system response, visible result, and next action for:

1. Repository discovery/selection
2. Configuration
3. Analysis start
4. Monitor/progress
5. Completion
6. Failure and partial completion
7. Overview/results
8. Evidence inspection
9. Assessment
10. Risk/impact/effort
11. Prioritization/backlog
12. Remediation planning
13. Re-analysis
14. Verification
15. Historical snapshots/comparison

Separate the normal analysis path from the remediation-verification path and identify where static sample snapshot AN-042, generated demo runs, and simulated post-change results are conflated or kept separate.

### 4. Perform the detailed AI-assisted remediation audit

Trace both current AI/remediation entry points and determine whether they form one coherent workflow:

- Debt detail/backlog into remediation workspace
- Remediation workspace proposal path
- AI insight history/detail path

For each conceptual stage—discovery, evidence, assessment, risk/impact/effort, priority, recommendation, proposal, files, diff, review, approve/reject, apply, re-analyze, verify, history—answer all 18 questions requested by the user. Use a consistent stage table with columns for:

- Existence and location
- Trigger/action
- Information shown
- Apparent system operation
- Next transition
- Implementation classification
- Transition clarity
- Trust sufficiency
- Reject/cancel support
- Affected-file inspectability
- Diff inspectability
- Review/approval support
- Recommendation-versus-applied distinction
- Re-analysis support
- Verification support
- History persistence/visibility
- Separation from deterministic analysis

Also document the exact allowed proposal state machine:

`Suggested → Reviewed → Approved → Applied → Verified`, with rejection paths from the permitted pre-application states, regeneration/revision behavior, confirmation dialogs, local event history, and any divergence between the central remediation page and AI detail workflow.

### 5. Audit trust and explainability boundaries

For each screen, classify displayed claims as:

- Measured evidence
- Computed assessment
- Risk/impact/effort estimate
- Prediction/projection
- AI explanation
- AI recommendation
- Proposed code change
- Applied change
- Verification result

Identify every location where categories are clearly labeled, mixed, unsupported, or potentially misleading. Specifically test whether the UI might imply:

- Generated code has already been applied
- A recommendation is a verified solution
- A projection is a guaranteed outcome
- Analysis is an AI opinion
- AI output is deterministic evidence
- Simulated after-values are measured history

### 6. Audit prediction/future outlook

Inventory every prediction-like element across landing, overview, evolution, and `/app/outlook`. For each, report:

- Current-state baseline
- Historical evidence shown
- Forecasted metric or risk
- Time horizon
- Uncertainty/confidence communication
- Relationship to historical data
- Whether it is fact, estimate, scenario, or unsupported visual claim
- Implementation classification

Cover projected debt, complexity, maintenance pressure, risk, and potential hotspots only where present.

### 7. Audit history and improvement proof

Inspect evolution, snapshot comparison, analysis history/list/detail, activity, AI insight history/detail, and remediation records. Determine whether a reviewer can connect:

- Repository and branch
- Snapshot/date/commit/scope
- Analysis state and source components
- Risk, debt, issues, complexity, architecture, and effort
- AI explanation/recommendation
- Remediation decision and actor/event timeline
- Applied intervention
- Re-analysis
- Verification
- Before/after change

Answer explicitly whether the current system can substantiate “Did the repository actually improve?” and distinguish archived sample trends from the locally simulated remediation result.

### 8. Build requirements traceability

Create a requirements coverage table with at least the requested rows:

- GitHub integration
- Repository management
- Git history mining
- SonarQube
- Architecture analysis
- Evidence aggregation
- Debt assessment
- Risk
- Impact
- Effort
- Prioritization
- Technical Debt Backlog
- Remediation
- Re-analysis
- Verification
- Historical snapshots
- Debt evolution
- Dashboard
- Architecture hotspots
- Debt item inspection
- AI explanations
- AI recommendations
- Future prediction

Add rows from the baseline where materially relevant, such as optional SATD, explainability/traceability, reproducibility, partial analysis, and human control. For every row provide requirement, current UI/flow, status, missing flag, notes, and implementation classification. Do not mark optional/stretch AI or prediction as missing MVP commitments without preserving the baseline’s scope distinction.

### 9. Identify workflow problems without redesigning UI

Analyze functional/product flow only:

- Redundant entry points, actions, data, or overlapping pages
- Dead ends and no-op actions
- Missing transitions and absent recovery paths
- Visually possible but unimplemented workflows
- Persona-specific gaps for engineers, tech leads, architects, and engineering managers
- Unnecessary workflow complexity, with current step count and a rationale for what can be merged or removed without losing engineering evidence

Recommendations will be workflow-level, not visual redesigns or component proposals.

### 10. Define the target workflow

After documenting current behavior, propose a product-level target flow that preserves the project’s evidence-first model:

`Repository → Analysis configuration → Evidence collection → Candidate assessment → Risk/impact/effort → Explainable priority → Human-selected remediation → Optional AI recommendation → Affected files/proposed diff → Human review → Approve or reject → Controlled application outside/through an explicit integration boundary → Re-analysis of a new commit → Verification against baseline criteria → Historical snapshot and before/after record`

The target flow must:

- Keep deterministic evidence separate from AI assistance and prediction
- Make provenance and uncertainty explicit
- Preserve human approval and rejection
- Never imply autonomous rewriting
- Require a real post-change commit and comparable scope before claiming verification
- Link remediation events to snapshots and history
- Minimize duplicate entry points and cognitive complexity
- Retain engineering evidence and traceability

Recommendations must describe workflow consolidation and information continuity, not UI redesign.

## Final Deliverable Structure

Use exactly these top-level sections and no alternative top-level organization:

### A. PRODUCT MAP

- Route/screen inventory table
- Major modals, dialogs, overlays, drawers, and shared states
- Per-screen purpose, goal, reachability, actions, information, destinations, previous/next pages, state handling, and simulation status

### B. COMPLETE USER FLOW

- Readable navigation tree beginning at Landing
- Actual alternate branches and cross-links
- Direct-route/guard/redirect notes

### C. PRIMARY USER JOURNEYS

For each journey: user goal, starting point, steps, decisions, actions, system response, end state, dead ends, missing/confusing transitions, and visual-only affordances.

### D. REPOSITORY ANALYSIS FLOW

- Lifecycle table with trigger, user action, system response, visible result, next action, and classification
- Separate normal analysis and remediation verification sequences

### E. AI REMEDIATION FLOW

- Detailed stage-by-stage trace
- All 18 requested questions answered for each relevant stage
- Proposal state machine and alternate AI history/detail route

### F. AI TRUST / EXPLAINABILITY AUDIT

- Concept separation matrix
- Mixing/misleading-risk findings
- Provenance, uncertainty, and human-control assessment

### G. PREDICTION FLOW

- Prediction-like element inventory and support/uncertainty/timeframe analysis

### H. ANALYSIS HISTORY FLOW

- Snapshot, comparison, evolution, activity, AI record, remediation, and verification continuity
- Explicit answer to “Did the repository actually improve?”

### I. REQUIREMENTS COVERAGE

- Documentation-to-current-product traceability table
- MVP versus optional/stretch distinction

### J. REDUNDANCIES

For each: location, duplicated concept, confusion risk, and recommended consolidation.

### K. DEAD ENDS

- No-op actions, weak endings, missing recovery, and action-to-verification breaks

### L. MISSING FLOWS

- Missing transitions/capabilities relative to current promises and documented requirements, without inventing implementation

### M. COMPLEX FLOWS

For each: current sequence, step count, complexity cause, removable/mergeable steps, and evidence that must remain.

### N. CURRENT vs TARGET AI REMEDIATION

- Stage matrix using EXISTS / PARTIALLY EXISTS / MISSING / UNCLEAR / MISLEADING
- Current behavior versus professional target behavior

### O. RECOMMENDED TARGET PRODUCT FLOW

- One coherent target tree and supporting rules for evidence, AI, approval, re-analysis, verification, and history

### P. TOP 10 MOST IMPORTANT CHANGES

- Ranked workflow-level changes with rationale, affected journey, trust/engineering value, and dependency/order where relevant

End section P with an explicit, evidence-based answer to the user’s final question about whether the current product offers a coherent and trustworthy end-to-end improvement workflow. The answer must distinguish prototype coherence from real integration/verification capability.

## Verification and Quality Checks

Before delivering the audit:

1. Confirm every route in `src/App.tsx` appears in the product map or is explicitly identified as a redirect/fallback.
2. Confirm every exported page component is accounted for.
3. Confirm each visible modal/dialog/overlay and shared offline/logout/search/navigation state is included.
4. Trace every material button/link in the primary analysis and remediation journeys to its actual outcome; label no-op and disabled behavior.
5. Confirm all remediation state transitions against `Prototype.tsx` rather than inferring from labels.
6. Confirm local persistence is described as `sessionStorage`, not backend history.
7. Confirm sample/static data, local simulation, visual-only states, and unknowns are consistently labeled.
8. Confirm all required A–P headings are present in exact order.
9. Confirm all requested requirements-coverage topics and all 18 AI remediation questions are answered.
10. Confirm no claim implies real GitHub auth, API integration, SonarQube execution, AI generation, code writing, commit/PR creation, analysis execution, or measured verification unless source evidence proves it.
11. Confirm recommendations stay at product-flow/information-flow level and do not redesign UI.
12. Confirm no repository files were modified; only the analysis document is produced.
