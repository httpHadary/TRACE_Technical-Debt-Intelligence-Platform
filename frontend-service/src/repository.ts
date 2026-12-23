import {
  debts,
  evidence,
  snapshots,
  trend,
  repos,
  repositoryFilePath,
  hotspots,
  aiRecords,
  activity,
  type Debt,
} from "./data"
import { archNodes, architectureEdges } from "./architectureData"
import { getRepositoryData } from "./catalog"
import type { Proposal, PlanState } from "./Prototype"
import { populateCustomerValidator } from "./customerValidatorPrototype"

export const activeRepository = repos[0]
export const latestSnapshot = snapshots[snapshots.length - 1]

type ProposedChange = {
  recommendation: string
  before: string
  after: string
}
const changes: Record<string, ProposedChange> = {
  "TD-101": {
    recommendation:
      "Extract payment validation into PaymentValidator and keep PaymentService focused on orchestration. Preserve validation order and exception behavior; add regression tests for declined and retried payments. Treat CY-01 as a separate dependency-boundary change rather than claiming this extraction resolves it.",
    before:
      '    if (amount.signum() <= 0) {\n        throw new IllegalArgumentException("Amount must be positive");\n    }',
    after: "    paymentValidator.validateAmount(amount);",
  },
  "TD-102": {
    recommendation:
      "Consolidate token-expiry checks into one AuthService method. Compare instants using the injected clock and retain existing invalid-token handling. Test expired tokens, boundary timestamps and session invalidation before approval.",
    before: "    return token.getExpiresAt().isBefore(clock.instant());",
    after: "    return !token.getExpiresAt().isAfter(clock.instant());",
  },
  "TD-103": {
    recommendation:
      "Route controller persistence access through PaymentService, preserving authorization and transaction boundaries. Review CY-01 with LedgerReconciler before applying the change; the controller should depend on orchestration rather than storage.",
    before: "    return ledgerRepository.findByPaymentId(paymentId);",
    after: "    return paymentService.findLedgerEntries(paymentId);",
  },
  "TD-104": {
    recommendation:
      "Extract duplicated transition persistence into one OrderService helper. Verify the allowed-transition matrix and duplicate-event handling. Preserve the existing OrderService → OrderHandler dependency direction and public endpoints.",
    before:
      "    order.setStatus(nextStatus);\n    orderRepository.save(order);",
    after: "    persistTransition(order, nextStatus);",
  },
  "TD-105": {
    recommendation:
      "Encapsulate query construction inside UserRepository and expose a named lookup. Bind input parameters and preserve paging and transaction semantics. Test empty results and special characters.",
    before:
      '    return query("SELECT u FROM User u WHERE u.email = \'" + email + "\'");',
    after:
      '    return entityManager.createQuery(\n        "SELECT u FROM User u WHERE u.email = :email", UserEntity.class)\n        .setParameter("email", email).getResultList();',
  },
  "TD-106": {
    recommendation:
      "Replace the legacy rounding workaround with an explicit HALF_EVEN policy in LedgerReconciler. Verify currency precision and reconciliation totals against existing cases; accounting behavior requires review before adoption.",
    before:
      "    return new BigDecimal(amount.doubleValue()).setScale(2, RoundingMode.HALF_UP);",
    after: "    return amount.setScale(2, RoundingMode.HALF_EVEN);",
  },
}

export function prepareProposal(debt: Debt, revision = 1, repositoryName = activeRepository.name): Proposal {
  const data = getRepositoryData(repositoryName)
  const { repository: activeRepository, repositoryFilePath, text } = data
  const latestSnapshot = data.snapshots[data.snapshots.length - 1]
  const templateId = debts[data.debts.findIndex((item) => item.id === debt.id)]?.id
  const change = changes[templateId]
  if (!change)
    throw new Error("This debt item already has verified historical evidence.")
  const related =
    templateId === "TD-101"
      ? ["PaymentValidator.java"]
      : templateId === "TD-103"
        ? ["PaymentService.java"]
        : []
  const files = [...new Set([debt.file, ...related.map(text)])]
  const path = repositoryFilePath(debt.file)
  const signature = ({
    "TD-101": "    public PaymentResult processPayment(BigDecimal amount) {",
    "TD-102": "    private boolean isExpired(Token token) {",
    "TD-103": "    public List<LedgerEntry> ledgerEntries(String paymentId) {",
    "TD-104": "    public void completeOrder(Order order, OrderStatus nextStatus) {",
    "TD-105": "    public List<UserEntity> findByEmail(String email) {",
    "TD-106": "    private BigDecimal normalizeAmount(BigDecimal amount) {",
  } as Record<string, string>)[debt.id]
  const supportingChange =
    templateId === "TD-101"
      ? {
          file: "PaymentValidator.java",
          code: '    public void validateAmount(BigDecimal amount) {\n        if (amount.signum() <= 0) {\n            throw new IllegalArgumentException("Amount must be positive");\n        }\n    }',
        }
      : templateId === "TD-103"
        ? {
            file: "PaymentService.java",
            code: "    public List<LedgerEntry> findLedgerEntries(String paymentId) {\n        return ledgerRepository.findByPaymentId(paymentId);\n    }",
          }
        : templateId === "TD-104"
          ? {
              file: "OrderService.java",
              code: "    private void persistTransition(Order order, OrderStatus nextStatus) {\n        order.setStatus(nextStatus);\n        orderRepository.save(order);\n    }",
            }
          : null
  const methods: Record<string, string> = {
    "TD-101": "    public void validatePayment(BigDecimal amount) {",
    "TD-102": "    public boolean isExpired(Token token) {",
    "TD-103": "    public List<LedgerEntry> findLedgerEntries(String paymentId) {",
    "TD-104": "    public void completeTransition(Order order, OrderStatus nextStatus) {",
    "TD-105": "    public List<UserEntity> findByEmail(String email) {",
    "TD-106": "    public BigDecimal round(BigDecimal amount) {",
  }
  const before = text(change.before).split("\n"), after = text(change.after).split("\n")
  const header = ` public class ${debt.file.replace(".java", "")} {\n ${text(methods[templateId])}`
  const mainDiff = `--- a/${path}\n+++ b/${path}\n@@ -40,${before.length + 4} +40,${after.length + 4} @@\n${header}\n${before.map((line) => `-${line}`).join("\n")}\n${after.map((line) => `+${line}`).join("\n")}\n     }\n }`
  const supportingDiff = supportingChange
    ? `\n\n--- a/${repositoryFilePath(text(supportingChange.file))}\n+++ b/${repositoryFilePath(text(supportingChange.file))}\n@@ -80,1 +80,${supportingChange.code.split("\n").length + 1} @@\n${text(supportingChange.code).split("\n").map((line) => `+${line}`).join("\n")}\n }`
    : ""
  return populateCustomerValidator({
    id: `REM-${debt.id.slice(3)}`,
    debtId: debt.id,
    snapshot: latestSnapshot.id,
    when: "May 20, 2026 · 15:10",
    state: "Suggested",
    revision,
    repository: activeRepository.name,
    branch: `techdebt360/${debt.id.toLowerCase()}`,
    baseCommit: latestSnapshot.commit,
    files,
    recommendation: text(change.recommendation).replace(
      "currency precision and reconciliation totals",
      repositoryName === "order-service" ? "quantity precision and allocation totals" : repositoryName === "customer-api" ? "numeric precision and synchronization results" : "currency precision and reconciliation totals",
    ),
    diff: mainDiff + supportingDiff,
    events: [
      {
        state: "Suggested",
        when: "May 20, 2026 · 15:10",
        actor: "TRACE",
      },
    ],
  })
}

export const repositoryProposals: Record<string, Proposal> = Object.fromEntries(
  debts
    .filter((debt) => debt.status !== "Resolved")
    .map((debt) => [debt.id, prepareProposal(debt)]),
)
repositoryProposals["TD-107"] = {
  id: "REM-107",
  debtId: "TD-107",
  snapshot: "AN-041",
  when: "May 12, 2026 · 12:15",
  state: "Verified",
  revision: 1,
  repository: activeRepository.name,
  branch: "techdebt360/td-107",
  baseCommit: "a81f32c",
  commit: latestSnapshot.commit,
  files: ["SessionCache.java"],
  recommendation:
    "Keep cache eviction inside SessionCache instead of invoking auth-module invalidation. Historical comparison confirms the former cross-module cycle is absent in AN-042.",
  diff: "--- a/src/main/java/auth/SessionCache.java\n+++ b/src/main/java/auth/SessionCache.java\n@@ -42,1 +42,1 @@\n-    authService.invalidateSession(sessionId);\n+    entries.remove(sessionId);",
  verification: {
    runId: latestSnapshot.id,
    when: "May 20, 2026 · 14:36",
    outcome: "Improved",
    metrics: { cycles: { before: 1, after: 0 } },
  },
  events: [
    { state: "Suggested", when: "May 12, 2026 · 12:15", actor: "TRACE" },
    {
      state: "Reviewed",
      when: "May 12, 2026 · 12:25",
      actor: "Maryam Hendawyyy",
    },
    {
      state: "Approved",
      when: "May 12, 2026 · 12:30",
      actor: "Maryam Hendawyyy",
    },
    {
      state: "Applied",
      when: "May 19, 2026 · 16:10",
      actor: "Maryam Hendawyyy",
    },
    { state: "Verified", when: "May 20, 2026 · 14:36", actor: "TRACE" },
  ],
}

// Re-evaluate the available evidence; never create a commit or infer new source measurements.
type AnalysisConfiguration = {
  target: string
  branch: string
  scope: string
  satd: boolean
}
export function analyzeRepositoryEvidence(
  configuration: AnalysisConfiguration,
) {
  const data = getRepositoryData(configuration.target)
  const { repository: activeRepository, debts, archNodes } = data
  const latestSnapshot = data.snapshots[data.snapshots.length - 1]
  if (
    configuration.target !== activeRepository.name ||
    configuration.branch !== activeRepository.branch
  )
    throw new Error(
      "Analysis evidence is not available for this branch. Review configuration.",
    )
  const scoped =
    configuration.scope === "Entire repository"
      ? debts
      : debts.filter((debt) =>
          configuration.scope.split(", ").includes(debt.module),
        )
  if (!scoped.length)
    throw new Error(
      "No artifacts match the selected analysis scope. Review configuration.",
    )
  if (
    scoped.some(
      (debt) =>
        !archNodes.some((node) => `${node.id}.java` === debt.file) ||
        debt.cx < 0 ||
        debt.churn < 0,
    )
  )
    throw new Error(
      "Analysis evidence could not be validated. Review the affected artifacts.",
    )
  return {
    id: `RUN-${Date.now()}`,
    when: new Date().toISOString(),
    target: configuration.target,
    branch: configuration.branch,
    scope: configuration.scope,
    status: "Completed",
    completed: configuration.satd ? 10 : 9,
    total: configuration.satd ? 10 : 9,
    summary:
      configuration.scope === "Entire repository"
        ? {
            debt: latestSnapshot.debt,
            high: latestSnapshot.high,
            effort: latestSnapshot.effort,
            cycles: latestSnapshot.cycles,
          }
        : {
            debt: scoped.filter((debt) => debt.status !== "Resolved").length,
            high: scoped.filter(
              (debt) => debt.risk === "High" && debt.status !== "Resolved",
            ).length,
            effort: scoped
              .filter((debt) => debt.status !== "Resolved")
              .reduce((sum, debt) => sum + debt.hours, 0),
            cycles: new Set(
              scoped.flatMap((debt) => (debt.cycle ? [debt.cycle] : [])),
            ).size,
          },
  }
}

export function evaluateAnalysisStage(configuration: AnalysisConfiguration, stage: string) {
  const dataset = getRepositoryData(configuration.target)
  const scoped = configuration.scope === "Entire repository" ? dataset.debts : dataset.debts.filter(debt => configuration.scope.split(", ").includes(debt.module))
  const artifacts = new Set(scoped.map(debt => debt.file))
  const signals = dataset.evidence.filter(evidence => artifacts.has(evidence.artifact) && (configuration.satd || evidence.src !== "SATD"))
  const assert = (valid: boolean, message: string) => { if (!valid) throw new Error(message) }
  if (stage === "repository") {
    assert(dataset.repository.name === configuration.target && dataset.repository.branch === configuration.branch, "Repository evidence does not match the selected branch.")
  } else if (stage === "git") {
    assert((dataset.repository.commits ?? 0) > 0 && scoped.every(debt => debt.churn >= debt.bugfix && debt.bugfix >= 0), "Git history evidence could not be validated.")
  } else if (stage === "static") {
    assert(signals.some(signal => signal.src === "Sonar") && scoped.every(debt => debt.cx >= 0 && debt.smells >= 0), "Static-analysis evidence could not be validated.")
  } else if (stage === "architecture") {
    const nodes = new Set(dataset.archNodes.map(node => node.id))
    assert(dataset.architectureEdges.every(([from, to]) => nodes.has(from) && nodes.has(to)), "Architecture contains an untraceable dependency.")
  } else if (stage === "satd") {
    assert(signals.filter(signal => signal.src === "SATD").every(signal => /TODO|FIXME/.test(signal.value)), "Self-admitted debt evidence is not traceable to a comment.")
  } else if (stage === "evidence") {
    assert(scoped.every(debt => signals.some(signal => signal.artifact === debt.file)), "An artifact is missing evidence traceability.")
  } else if (stage === "assessment") {
    assert(scoped.every(debt => debt.src.length > 0 && ["Critical", "High", "Medium", "Low", "Resolved"].includes(debt.risk)), "Debt assessment is incomplete.")
  } else if (stage === "risk") {
    assert(scoped.every(debt => debt.hours > 0 && ["High", "Medium", "Low"].includes(debt.impact)), "Impact or effort assessment is incomplete.")
  } else if (stage === "priority") {
    assert(scoped.every(debt => /^P\d+$/.test(debt.priority)), "Prioritization is incomplete.")
    return [...scoped].sort((first, second) => Number(first.priority.slice(1)) - Number(second.priority.slice(1)))
  }
  return signals
}

export const repositoryRuns = snapshots.map((snapshot) => ({
  id: snapshot.id,
  when: `${snapshot.date}, 2026`,
  target: activeRepository.name,
  branch: activeRepository.branch,
  scope: "Entire repository",
  status: snapshot.status,
  completed: snapshot.src.includes("SATD") ? 10 : 9,
  total: snapshot.src.includes("SATD") ? 10 : 9,
  satd: snapshot.src.includes("SATD"),
}))
export const repositoryPlans: Record<string, PlanState> = Object.fromEntries(
  debts
    .filter((debt) => debt.status !== "Detected")
    .map((debt) => [
      debt.id,
      debt.status === "Resolved"
        ? "Verified"
        : debt.status === "Planned"
          ? "Planned"
          : "In progress",
    ]),
)

export function answerRepositoryQuestion(question: string, selected?: Debt, repositoryName = activeRepository.name) {
  const data = getRepositoryData(repositoryName)
  const { debts, evidence, snapshots, trend, architectureEdges, archNodes, text } = data
  const latestSnapshot = snapshots[snapshots.length - 1]
  const q = question.toLowerCase()
  const debt =
    (selected ? debts.find(debt => debt.id === selected.id) : undefined) ??
    debts.find(
      (item) =>
        q.includes(item.id.toLowerCase()) ||
        q.includes(item.file.toLowerCase().replace(".java", "")),
    ) ??
    debts[0]
  let answer: string
  if (/changed|compar|improv|last.*analys/.test(q)) {
    const previous = snapshots[snapshots.length - 2]
    answer = `${previous.id} → ${latestSnapshot.id}: debt candidates ${previous.debt} → ${latestSnapshot.debt}, high-risk candidates ${previous.high} → ${latestSnapshot.high}, cycles ${previous.cycles} → ${latestSnapshot.cycles}, estimated effort ${previous.effort}h → ${latestSnapshot.effort}h. Repository health improved, but ${debts[0].file} still has complexity ${debts[0].cx} and ${debts[0].bugfix} bug-fix commits. Aggregate improvement does not prove every intervention was effective. ${debts[6].file}'s historical re-analysis confirms its cycle is no longer detectable.`
  } else if (/future|continues|trajectory|pattern|predict/.test(q)) {
    const first = trend[0],
      last = trend[trend.length - 1]
    answer = `Recorded debt fell from ${first.debt} to ${last.debt} candidates across the observation period. ${debts[0].file} has ${debts[0].churn} changes in 90 days, so concentrated maintenance pressure can persist despite improving aggregate health. Extrapolate the observed trend only as an estimate; changes in scope, staffing or remediation can reverse it. Watch ${debts[0].file} and ${debts[1].file} in the next analysis.`
  } else if (/architecture|depend|cycle|affected.*file/.test(q)) {
    const node = debt.file.replace(".java", "")
    const outgoing = architectureEdges
      .filter(([from]) => from === node)
      .map(([, to]) => `${to}.java`)
    const incoming = architectureEdges
      .filter(([, to]) => to === node)
      .map(([from]) => `${from}.java`)
    answer = `${debt.file} belongs to ${debt.module}. Dependencies: ${outgoing.join(", ") || "none"}. Dependents: ${incoming.join(", ") || "none"}. CY-01 connects ${data.cycleIds.join(" → ")} → ${data.cycleIds[0]}. Review these three files together; containment links in topology are not dependency edges. The graph contains ${archNodes.length} focused artifacts across six modules.`
  } else if (/remediat|recommend|propos|fix|priorit|first/.test(q)) {
    const recommendation = changes[`TD-${101 + debts.findIndex((entry) => entry.id === debt.id)}`]?.recommendation
    answer = `${debt.priority} · ${debt.id}: ${debt.title}. Risk ${debt.risk}, impact ${debt.impact}, estimated effort ${debt.hours}h. ${recommendation ? text(recommendation) : "Review the verified historical intervention."} Ranking considers converging evidence, impact and effort—not complexity alone. Review the exact proposed revision, approve it, apply through a dedicated remediation branch, then compare post-change evidence before marking it verified.`
  } else {
    answer = `${debt.file} is assessed from ${debt.src.join(", ")} evidence: ${debt.churn} changes in 90 days, ${debt.bugfix} bug-fix commits, cognitive complexity ${debt.cx}, and ${debt.smells} code smells${
      debt.cycle ? `, with dependency cycle ${debt.cycle}` : ""
    }. These signals together support ${debt.risk.toLowerCase()} maintenance risk and ${debt.priority} prioritization. Inspect the evidence and affected dependency paths before choosing a change.`
  }
  return {
    answer: text(answer),
    references: [
      latestSnapshot.id,
      debt.id,
      debt.file,
      ...evidence
        .filter((item) => item.artifact === debt.file)
        .map((item) => `${item.src}: ${item.metric}`),
    ],
  }
}


export function getRepositoryWorkspace(name: string) {
  const data = getRepositoryData(name)
  const latest = data.snapshots[data.snapshots.length - 1]
  const proposals = Object.fromEntries(data.debts.map((debt) => {
    if (debt.status !== "Resolved") return [debt.id, prepareProposal(debt, 1, name)]
    const source = repositoryProposals["TD-107"]
    return [debt.id, {
      ...source, id: `REM-${debt.id.slice(3)}`, debtId: debt.id, repository: name,
      snapshot: data.snapshots[data.snapshots.length - 2].id,
      branch: `techdebt360/${debt.id.toLowerCase()}`, baseCommit: data.snapshots[2].commit,
      commit: latest.commit, files: [debt.file], recommendation: data.text(source.recommendation!),
      diff: data.text(source.diff!), pullRequestState: "Merged" as const,
      verification: { ...source.verification!, runId: latest.id, when: data.repository.last }, reviewedFiles: [data.repositoryFilePath(debt.file)],
      events: source.events?.map((event) => ({ ...event, when: event.state === "Applied" ? name === "order-service" ? "May 17, 2026 · 16:10" : name === "customer-api" ? "May 18, 2026 · 16:10" : event.when : event.state === "Verified" ? data.repository.last : event.when })),
    }]
  })) as Record<string, Proposal>
  return {
    proposals, proposalHistory: [] as Proposal[],
    plans: Object.fromEntries(data.debts.filter((debt) => debt.status !== "Detected").map((debt) => [debt.id, debt.status === "Resolved" ? "Verified" : debt.status === "Planned" ? "Planned" : "In progress"])) as Record<string, PlanState>,
    runs: data.snapshots.map((snapshot) => ({ id: snapshot.id, when: `${snapshot.date}, 2026`, target: name, branch: data.repository.branch, scope: "Entire repository", status: snapshot.status, completed: snapshot.src.includes("SATD") ? 10 : 9, total: snapshot.src.includes("SATD") ? 10 : 9, satd: snapshot.src.includes("SATD") })),
    analysis: { target: name, branch: data.repository.branch, scope: "Entire repository", period: "Last 12 months", satd: true },
    latestRun: latest.id,
  }
}
