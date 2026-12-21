# TRACE
### Technical Debt Intelligence

**Every problem leaves a trace.**

Detect. Predict. Prioritize. Remediate.

## Project Description

TRACE is an AI-powered Technical Debt Intelligence Platform designed to help software engineering teams understand, manage, and reduce technical debt throughout the software development lifecycle.

Unlike conventional static analysis tools that provide isolated snapshots of code quality, TRACE combines repository mining, static analysis, machine learning, natural language processing, and large language models to deliver a comprehensive view of a software system's technical health.

The platform goes beyond identifying existing code quality issues by analyzing software evolution, predicting future debt accumulation, assessing architectural risks, and providing actionable, data-driven remediation recommendations.

TRACE aims to transform technical debt management from a reactive maintenance activity into a proactive, measurable, and intelligent engineering process.

## Project Scope

TRACE covers the technical debt lifecycle through the following capabilities:

- **Technical Debt Detection:** Identify and classify code, design, architecture, and test debt using static analysis and custom detection techniques.

- **Self-Admitted Technical Debt Detection:** Extract and classify technical debt explicitly acknowledged in source code comments using NLP techniques.

- **Repository Mining:** Analyze Git history, commits, pull requests, contributors, and code evolution to understand development patterns and their relationship with technical debt.

- **Technical Debt Prediction:** Apply machine learning to forecast future debt accumulation, maintainability degradation, and file-level risk.

- **Architecture Analysis:** Detect architectural and design smells, dependency issues, and structural weaknesses across software modules.

- **Debt Prioritization:** Rank identified debt items based on severity, change frequency, defect probability, business criticality, remediation effort, and architectural impact.

- **AI-Assisted Remediation:** Generate refactoring recommendations and code improvements using large language models.

- **Remediation Impact Tracking:** Measure changes in code quality, maintainability, and technical debt before and after remediation.

- **Return on Investment Estimation:** Estimate the expected benefits and effort associated with resolving individual debt items.

- **Explainable AI:** Provide transparent explanations of machine learning predictions and prioritization decisions.

- **Analytics and Visualization:** Present technical debt insights, risk assessments, architectural dependencies, and remediation progress through interactive dashboards.

## Frontend development

The React/Vite application is in `frontend/`. From the repository root, install its locked dependencies and start the development server with:

```powershell
cd frontend
corepack pnpm install --frozen-lockfile
corepack pnpm dev
```

Use Node.js 22 and the pnpm version declared in `frontend/package.json`. Run `corepack pnpm typecheck` and `corepack pnpm build` from `frontend/` to validate the application.
