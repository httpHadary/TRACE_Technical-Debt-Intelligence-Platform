# TRACE Brand Guidelines

## Official identity

- **Name:** TRACE
- **Meaning:**
  - **T** — Technical Debt
  - **R** — Risk
  - **A** — Analysis
  - **C** — Classification
  - **E** — Evaluation
- **Primary slogan:** “Every problem leaves a trace.”
- **Supporting message:** “Detect. Predict. Prioritize. Remediate.”
- **Positioning:** AI-Powered Software Engineering Intelligence; a Technical Debt Intelligence Platform.
- **Mission:** To make technical debt visible, measurable, predictable, and actionable.
- **Vision:** A future where engineering teams can anticipate software deterioration, make informed maintenance decisions, and continuously improve the quality and maintainability of their systems.
- **Audience:** Project managers and Scrum masters, software developers, software architects, engineering teams, technical leads, and engineering managers.
- **Core value:** Connect repository history, code analysis, architecture insights, and predictive intelligence so teams can understand where technical debt exists, why it exists, how it may evolve, and what to consider next.

TRACE connects engineering signals to help teams understand technical debt, its risks, and possible responses. The frontend must distinguish prototype screens and sample data from service-backed functionality.

## Core pillars

- **Detect:** Identify code, design, architecture, test, and self-admitted technical debt.
- **Predict:** Forecast debt accumulation and maintainability degradation.
- **Prioritize:** Rank remediation by risk, business impact, and expected ROI.
- **Remediate:** Offer AI-assisted refactoring recommendations and track their effects, with human review and approval.

These describe the product framework. Do not imply that a pillar is live in a deployment unless the configured services and behavior have been verified.

## Personality and voice

TRACE should sound intelligent, precise, clear, reliable, and proactive. Write like an experienced software engineer: confident, analytical, direct, and technically credible. Prefer evidence, limits, and actionable engineering value over broad AI claims.

### Messaging examples

**Approved**

- “Every problem leaves a trace.”
- “Software systems leave traces of every engineering decision. TRACE turns those traces into intelligence.”
- “Review evidence and understand the reasoning behind a priority.”
- “This prototype illustrates the intended workflow; service-backed behavior depends on deployment configuration.”

**Avoid**

- Unsupported outcome guarantees, statistics, or claims of autonomous fixes.
- Describing prototype/sample data as a live repository analysis.
- Calling forecasts certain or presenting an AI recommendation as an applied change.
- Exaggerated claims such as “eliminates all technical debt.”

Use secondary slogans from the source identity only when they fit the page. Keep the primary slogan as the main brand line.

## Visual and logo guidance

- Preserve the existing Figma UI palette, gradients, status colors, and typography. The brand document’s initial navy, blue, and teal direction does not authorize a theme change.
- The supplied identity PDF contains logo concepts but no final approved logo asset. Do not create a substitute logo or treat a generic icon as approved artwork.
- The frontend currently centralizes its pre-existing Figma wordmark/mark in the shared `Logo` component. Treat that mark as provisional until approved assets are supplied.
- Place approved public assets under `frontend-service/public/brand/` and reference them through the shared `Logo` component so updates do not require edits across pages.
- Prefer transparent SVG assets. Preserve their proportions and provide meaningful alternative text when rendered as images.

Expected asset names when supplied:

- `trace-logo.svg` — primary wordmark for the light interface.
- `trace-logo-dark.svg` — wordmark variant for dark backgrounds.
- `trace-icon.svg` — standalone approved symbol for compact UI placements.
- `favicon.svg` — browser icon derived from the approved symbol.
- `trace-logo.png` — transparent raster fallback only when needed.

Do not point the application at missing assets. Add the favicon reference only after the approved favicon file is present.

## Frontend audit notes

- Browser title and metadata use TRACE.
- The shared wordmark, landing page, sign-in, repository setup, assistant exports, evidence tooltip, and conceptual CLI copy use the TRACE identity.
- The landing page uses the primary slogan and supporting message while retaining the existing interface layout and palette.
- CLI package names and commands vary by deployment and are not asserted by the frontend guide.
- Legacy storage keys, event names, branch prefixes, and integration identifiers remain internal compatibility details. Do not rename them as part of a copy-only brand change without coordinating an API/data migration.
- The interface includes prototype state and sample data. Do not describe it as connected to a live backend unless verified for the deployment.

## Brand audit checklist

- [x] Search frontend source and HTML for old product names and branding strings.
- [x] Update the browser title, metadata, shared wordmark, navigation label, landing page, sign-in, repository setup, assistant exports, dialogs, evidence hint, and product/CLI guides.
- [x] Use the primary slogan and supporting message in the landing page without changing its layout structure.
- [x] Replace unsupported sample CLI commands, credentials, and result statistics with deployment-dependent guidance.
- [x] Preserve the existing Figma palette and styling tokens; no CSS palette file was changed.
- [x] Record legacy storage, event, and branch identifiers as compatibility details rather than changing them.
- [ ] Add approved logo and favicon assets when they are supplied.
- [ ] Add automated tests or linting if and when those checks are configured for this frontend.

## Source

Brand facts above follow the supplied **TRACE Brand Identity.pdf**. The current React/Vite source defines the frontend implementation and its service-connection behavior.
