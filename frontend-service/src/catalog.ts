import * as base from "./data"
import * as architecture from "./architectureData"

export function getSpatialGraph(repository: string, nodes: typeof architecture.archNodes, edges: typeof architecture.edges) {
  const modules = [...new Set(nodes.map((node) => node.cl))]
  const spatialNodes = [
    { id: repository, type: "repository", module: "", position: [0, 1.3, 0] },
    ...modules.flatMap((module, index) => {
      const angle = index / modules.length * Math.PI * 2 + 0.3
      const files = nodes.filter((node) => node.cl === module)
      return [
        { id: module, type: "module", module, position: [Math.cos(angle) * 6, 0.5, Math.sin(angle) * 6] },
        ...files.map((node, fileIndex) => {
          const branchAngle = angle + (fileIndex - (files.length - 1) / 2) * 0.32
          const radius = node.kind === "leaf" ? 12.8 : 10
          return { id: node.id, type: node.kind === "leaf" ? "leaf" : "file", module, position: [Math.cos(branchAngle) * radius, node.kind === "leaf" ? 0.4 : 2.5, Math.sin(branchAngle) * radius] }
        }),
      ]
    }),
  ]
  return {
    spatialNodes,
    graphEdges: [
      ...spatialNodes.filter((node) => node.type !== "repository").map((node) => ({ from: node.type === "module" ? repository : node.module, to: node.id, hierarchy: true })),
      ...edges.map(([from, to]) => ({ from, to, hierarchy: false })),
    ],
  }
}

const identity = (value: string) => value
const paymentDebts = base.debts.map((debt) => debt.id === "TD-106" ? { ...debt, cycle: "CY-01", src: [...debt.src, "Arch" as base.Src], ev: 6 } : debt)
const paymentEvidence = [
  ...base.evidence,
  { src: "Sonar" as base.Src, kind: "observed", metric: "Duplicated lines", value: "4.2%", artifact: "AuthService.java", ctx: "AN-042 · f91c20d", contrib: "Medium" },
  { src: "Sonar" as base.Src, kind: "observed", metric: "Duplicated lines", value: "3.1%", artifact: "PaymentController.java", ctx: "AN-042 · f91c20d", contrib: "Low" },
  { src: "Arch" as base.Src, kind: "structural", metric: "Dependency cycle", value: "CY-01 · 3 files", artifact: "LedgerReconciler.java", ctx: "AN-042 graph", contrib: "High" },
  { src: "Arch" as base.Src, kind: "structural", metric: "Cross-module dependencies", value: "0", artifact: "SessionCache.java", ctx: "AN-042 graph", contrib: "Low" },
]
const payment = {
  repository: base.repos[0],
  debts: paymentDebts, hotspots: base.hotspots, evidence: paymentEvidence,
  snapshots: base.snapshots, trend: base.trend, aiRecords: base.aiRecords, activity: base.activity,
  archNodes: architecture.archNodes, architectureEdges: architecture.edges,
  clusters: architecture.clusters, cycleIds: architecture.cycle,
  ...getSpatialGraph(base.repos[0].name, architecture.archNodes, architecture.edges),
  text: identity,
  repositoryFilePath: base.repositoryFilePath,
}
export type RepositoryData = typeof payment

function createDataset(index: number, names: string[], modules: string[], prefix: string, latestNumber: number): RepositoryData {
  const originalNames = architecture.archNodes.map((node) => node.id)
  const moduleNames = architecture.clusters.map((cluster) => cluster.n)
  const mappings: Record<string, string> = {
    ...Object.fromEntries(originalNames.map((name, i) => [name, names[i]])),
    ...Object.fromEntries(moduleNames.map((name, i) => [name, modules[i]])),
    ...Object.fromEntries(base.debts.map((debt, i) => [debt.id, `TD-${index * 100 + 101 + i}`])),
    ...Object.fromEntries(base.snapshots.map((snapshot, i) => [snapshot.id, `AN-${String(latestNumber - 3 + i).padStart(3, "0")}`])),
    ...Object.fromEntries(base.aiRecords.map((record, i) => [record.id, `AI-${index * 100 + 118 - i}`])),
    "payment-service": base.repos[index].name,
    "f91c20d": index === 1 ? "d6a82bc" : "b42e1a9",
    "a81f32c": index === 1 ? "f27c163" : "a71cf8b",
    "e77b9a0": index === 1 ? "c43a721" : "912fbce",
    "c04d7e1": index === 1 ? "ae681f0" : "cf74028",
    "Payment": prefix,
    "payment": prefix.toLowerCase(),
    "paymentValidator": index === 1 ? "orderValidator" : "customerValidator",
    "paymentService": index === 1 ? "orderCoordinator" : "customerService",
    "paymentId": index === 1 ? "orderId" : "customerId",
    "ledgerRepository": index === 1 ? "inventoryRepository" : "auditRepository",
    "LedgerEntry": index === 1 ? "InventoryEntry" : "AuditEntry",
    "authService": index === 1 ? "orderAccessService" : "identityService",
    "orderRepository": index === 1 ? "fulfillmentRepository" : "addressRepository",
    "OrderStatus": index === 1 ? "FulfillmentStatus" : "AddressStatus",
  }
  const pattern = new RegExp(Object.keys(mappings).sort((a, b) => b.length - a.length).map((key) => key === "auth" ? "\\bauth\\b" : key.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|"), "g")
  const text = (value: string) => value.replace(pattern, (match) => mappings[match]).replace(/\bmain(?=\s|$)/g, base.repos[index].branch)
  const debtTotal = index === 1 ? 21 : 14
  const titles = index === 1 ? [
    "Order orchestration concentrates changes and defects", "Order access token expiry retains an unresolved FIXME",
    "Order controller bypasses orchestration for inventory reads", "Fulfillment transitions are duplicated across handlers",
    "Customer repository exposes query building to callers", "Inventory allocation retains a legacy precision workaround (TODO)",
    "Order cache invalidation crossed the access-module boundary",
  ] : [
    "Customer orchestration concentrates changes and defects", "Identity token expiry retains an unresolved FIXME",
    "Customer controller reaches audit persistence directly", "Address transitions are duplicated across handlers",
    "Profile repository exposes query building to callers", "Profile synchronization retains a precision workaround (TODO)",
    "Profile cache invalidation crossed the identity-module boundary",
  ]
  const debts = payment.debts.map((debt, i) => ({
    ...debt, id: text(debt.id), title: titles[i], file: text(debt.file), module: text(debt.module),
    risk: (i < (index === 1 ? 2 : 1) ? "High" : debt.status === "Resolved" ? "Low" : "Medium") as base.Risk,
    churn: Math.max(2, debt.churn - index * 9),
    cx: Math.max(3, debt.cx - index * 2), bugfix: Math.max(0, debt.bugfix - index * 2),
    smells: Math.max(0, debt.smells - index), hours: Math.max(2, debt.hours - index),
    detected: debt.detected === "May 20" ? base.repos[index].last.split(",")[0] : debt.detected,
  }))
  const effort = debts.filter((debt) => debt.status !== "Resolved").reduce((sum, debt) => sum + debt.hours, 0)
  const snapshots = base.snapshots.map((snapshot, i) => ({
    ...snapshot, id: text(snapshot.id), commit: text(snapshot.commit),
    debt: debtTotal + [12, 8, 4, 0][i], high: (index === 1 ? 2 : 1) + [6, 4, 2, 0][i],
    effort: effort + [37, 25, 14, 0][i], cx: Math.max(4, snapshot.cx - index * 2),
    smells: Math.max(1, snapshot.smells - index),
    date: i === 3 ? base.repos[index].last.split(",")[0] : snapshot.date,
  }))
  const latest = snapshots[3]
  const repository = {
    ...base.repos[index], status: "Completed" as base.AnStatus, lang: "Java",
    snapshot: latest.id, debt: latest.debt, high: latest.high,
    findings: index === 1 ? 186 : 124, commits: index === 1 ? 1486 : 974, files: index === 1 ? 382 : 216,
  }
  const archNodes = architecture.archNodes.map((node, i) => {
    const debt = debts.find((entry) => entry.file === `${names[i]}.java`)
    return { ...node, id: names[i], cl: text(node.cl), debt: node.debt ? text(node.debt) : undefined, risk: debt?.risk ?? node.risk, cx: debt?.cx ?? Math.max(2, node.cx - index), churn: debt?.churn ?? Math.max(2, node.churn - index * 2) }
  })
  const edges = architecture.edges.map(([from, to]) => [text(from), text(to)] as [string, string])
  const evidence = payment.evidence.map((entry) => {
    const debt = debts.find((item) => item.file === text(entry.artifact))
    return {
      ...entry, artifact: text(entry.artifact), ctx: text(entry.ctx),
      value: entry.metric === "Cognitive complexity" ? String(debt?.cx)
        : entry.metric === "Code smells" ? String(debt?.smells)
          : entry.metric === "Churn (90d)" ? `${debt?.churn} changes`
            : entry.metric === "Bug-fix commits" ? `${debt?.bugfix} of ${debt?.churn}` : text(entry.value),
    }
  })
  return {
    repository, debts, snapshots, evidence,
    hotspots: base.hotspots.map((hotspot) => ({ ...hotspot, f: text(hotspot.f), m: text(hotspot.m) })),
    trend: [...base.trend.slice(0, 2).map((point, i) => ({ ...point, debt: debtTotal + 16 - i * 2, high: latest.high + 8 - i, effort: effort + 44 - i * 4 })), ...snapshots.map((snapshot) => ({ d: snapshot.date, debt: snapshot.debt, high: snapshot.high, effort: snapshot.effort, cycles: snapshot.cycles, cx: snapshot.cx, smells: snapshot.smells }))],
    aiRecords: base.aiRecords.map((record) => ({ ...record, id: text(record.id), intent: text(record.intent), artifact: text(record.artifact), snap: text(record.snap) })),
    activity: [
      { t: "ANALYSIS", c: "var(--accent)", m: `Snapshot #${latest.id} completed`, d: `${latest.commit} · ${latest.src.length} components · ${latest.dur}`, w: repository.last },
      { t: "COMPARISON", c: "var(--low)", m: `${snapshots[2].id} compared with ${latest.id}`, d: `${snapshots[2].debt} → ${latest.debt} candidates · ${snapshots[2].high} → ${latest.high} high risk`, w: repository.last },
      { t: "REMEDIATION", c: "var(--med)", m: `${debts[0].id} prioritized for review`, d: `${debts[0].file} · ${debts[0].hours}h estimated effort`, w: repository.last },
    ],
    archNodes, architectureEdges: edges,
    clusters: architecture.clusters.map((cluster) => ({ ...cluster, n: text(cluster.n) })),
    cycleIds: architecture.cycle.map(text),
    ...getSpatialGraph(repository.name, archNodes, edges),
    text,
    repositoryFilePath: (file: string) => `src/main/java/${archNodes.find((node) => `${node.id}.java` === file)?.cl ?? modules[1]}/${file}`,
  }
}

const order = createDataset(1, ["OrderController", "OrderMapper", "OrderCoordinator", "FulfillmentRetryPolicy", "OrderValidator", "InventoryAllocator", "InventoryRepository", "OrderAccessService", "OrderCache", "FulfillmentService", "FulfillmentHandler", "CustomerRepository", "CustomerEntity"], ["order/api", "order/core", "inventory/core", "access", "fulfillment/core", "customer/data"], "Order", 17)
const customer = createDataset(2, ["CustomerController", "CustomerMapper", "CustomerService", "CustomerRetryPolicy", "CustomerValidator", "ProfileSynchronizer", "AuditRepository", "IdentityService", "ProfileCache", "AddressService", "AddressHandler", "ProfileRepository", "ProfileEntity"], ["customer/api", "customer/core", "customer/sync", "identity", "address/core", "profile/data"], "Customer", 9)
export const repositoryCatalog: Record<string, RepositoryData> = { [payment.repository.name]: payment, [order.repository.name]: order, [customer.repository.name]: customer }
export const connectedRepositories = Object.values(repositoryCatalog).map((dataset) => dataset.repository)
export const getRepositoryData = (name: string) => repositoryCatalog[name] ?? payment
