export type Src = 'Sonar' | 'Git' | 'Arch' | 'SATD'
export type Risk = 'Critical' | 'High' | 'Medium' | 'Low' | 'Resolved'
export type DebtStatus = 'Detected' | 'Planned' | 'In Progress' | 'Resolved'
export type AnStatus = 'Queued' | 'Running' | 'Completed' | 'Failed' | 'Partially Completed'

export const repos = [
  { name: 'payment-service', owner: 'northwind-eng', branch: 'main', last: 'May 20, 2026 · 14:32', status: 'Completed' as AnStatus, debt: 35, high: 6, risk: 'Medium' as Risk, lang: 'Java', snapshot: 'AN-042', findings: 312, commits: 2184, files: 640 },
  { name: 'order-service', owner: 'northwind-eng', branch: 'main', last: 'May 18, 2026 · 09:10', status: 'Completed' as AnStatus, debt: 21, high: 2, risk: 'Medium' as Risk, lang: 'Java', snapshot: 'AN-017' },
  { name: 'customer-api', owner: 'northwind-eng', branch: 'develop', last: 'May 19, 2026 · 17:48', status: 'Partially Completed' as AnStatus, debt: 14, high: 1, risk: 'Medium' as Risk, lang: 'Kotlin', snapshot: 'AN-009' },
  { name: 'analytics-engine', owner: 'northwind-data', branch: 'main', last: 'May 11, 2026 · 22:05', status: 'Failed' as AnStatus, debt: 48, high: 9, risk: 'Critical' as Risk, lang: 'Java', snapshot: 'AN-021' },
  { name: 'notification-gateway', owner: 'northwind-eng', branch: 'main', last: 'Never analyzed', status: 'Queued' as AnStatus, debt: 0, high: 0, risk: 'Low' as Risk, lang: 'Java', snapshot: '—' },
]

export type Debt = {
  id: string; title: string; file: string; module: string; risk: Risk; impact: 'High' | 'Medium' | 'Low'; effort: 'High' | 'Medium' | 'Low'; hours: number
  priority: string; status: DebtStatus; src: Src[]; ev: number; detected: string; churn: number; bugfix: number; cx: number; smells: number; cycle?: string
}
export const debts: Debt[] = [
  { id: 'TD-101', title: 'Payment orchestration concentrates change and defects', file: 'PaymentService.java', module: 'payment/core', risk: 'High', impact: 'High', effort: 'Medium', hours: 14, priority: 'P1', status: 'In Progress', src: ['Sonar', 'Git', 'Arch'], ev: 7, detected: 'May 20', churn: 86, bugfix: 14, cx: 24, smells: 8, cycle: 'CY-01' },
  { id: 'TD-102', title: 'Auth token handling with unresolved FIXME and duplication', file: 'AuthService.java', module: 'auth', risk: 'High', impact: 'High', effort: 'Low', hours: 6, priority: 'P2', status: 'Planned', src: ['Sonar', 'Git', 'SATD'], ev: 6, detected: 'May 20', churn: 61, bugfix: 9, cx: 19, smells: 5 },
  { id: 'TD-103', title: 'Controller depends on persistence layer directly', file: 'PaymentController.java', module: 'payment/api', risk: 'High', impact: 'Medium', effort: 'Medium', hours: 10, priority: 'P3', status: 'Detected', src: ['Arch', 'Sonar'], ev: 4, detected: 'May 20', churn: 44, bugfix: 6, cx: 15, smells: 4, cycle: 'CY-01' },
  { id: 'TD-104', title: 'Order lifecycle logic duplicated across handlers', file: 'OrderService.java', module: 'order/core', risk: 'Medium', impact: 'Medium', effort: 'Medium', hours: 12, priority: 'P4', status: 'Detected', src: ['Sonar', 'Git'], ev: 4, detected: 'May 12', churn: 52, bugfix: 5, cx: 17, smells: 6 },
  { id: 'TD-105', title: 'Repository exposes query building to callers', file: 'UserRepository.java', module: 'user/data', risk: 'Medium', impact: 'Low', effort: 'Low', hours: 4, priority: 'P5', status: 'Planned', src: ['Sonar', 'Arch'], ev: 3, detected: 'May 12', churn: 18, bugfix: 2, cx: 9, smells: 3 },
  { id: 'TD-106', title: 'Ledger reconciliation uses legacy rounding workaround (TODO)', file: 'LedgerReconciler.java', module: 'payment/ledger', risk: 'Medium', impact: 'High', effort: 'High', hours: 15, priority: 'P6', status: 'Detected', src: ['SATD', 'Git', 'Sonar'], ev: 5, detected: 'Apr 28', churn: 33, bugfix: 7, cx: 21, smells: 5 },
  { id: 'TD-107', title: 'Session cache invalidation reaches into auth module', file: 'SessionCache.java', module: 'auth', risk: 'Low', impact: 'Low', effort: 'Low', hours: 3, priority: 'P7', status: 'Resolved', src: ['Arch'], ev: 2, detected: 'Apr 28', churn: 7, bugfix: 0, cx: 6, smells: 1 },
]

export const hotspots = [
  { f: 'PaymentService.java', m: 'payment/core', x: 82, y: 78, r: 24 },
  { f: 'AuthService.java', m: 'auth', x: 66, y: 62, r: 20 },
  { f: 'PaymentController.java', m: 'payment/api', x: 48, y: 58, r: 17 },
  { f: 'OrderService.java', m: 'order/core', x: 58, y: 40, r: 18 },
  { f: 'LedgerReconciler.java', m: 'payment/ledger', x: 34, y: 72, r: 15 },
  { f: 'UserRepository.java', m: 'user/data', x: 20, y: 26, r: 11 },
  { f: 'SessionCache.java', m: 'auth', x: 12, y: 14, r: 8 },
  { f: 'InvoiceMapper.java', m: 'payment/api', x: 38, y: 22, r: 9 },
  { f: 'RetryPolicy.java', m: 'payment/core', x: 72, y: 24, r: 10 },
]

export const snapshots = [
  { id: 'AN-038', date: 'Apr 28', commit: 'c04d7e1', debt: 48, high: 13, cycles: 4, effort: 118, cx: 31, smells: 14, risk: 'High' as Risk, status: 'Completed' as AnStatus, src: ['Sonar', 'Git', 'Arch'] as Src[], dur: '6m 41s' },
  { id: 'AN-040', date: 'May 05', commit: 'e77b9a0', debt: 44, high: 12, cycles: 4, effort: 108, cx: 28, smells: 11, risk: 'High' as Risk, status: 'Completed' as AnStatus, src: ['Sonar', 'Git', 'Arch', 'SATD'] as Src[], dur: '7m 12s' },
  { id: 'AN-041', date: 'May 12', commit: 'a81f32c', debt: 42, high: 11, cycles: 3, effort: 96, cx: 24, smells: 8, risk: 'High' as Risk, status: 'Completed' as AnStatus, src: ['Sonar', 'Git', 'Arch', 'SATD'] as Src[], dur: '7m 03s' },
  { id: 'AN-042', date: 'May 20', commit: 'f91c20d', debt: 35, high: 6, cycles: 1, effort: 61, cx: 11, smells: 2, risk: 'Medium' as Risk, status: 'Completed' as AnStatus, src: ['Sonar', 'Git', 'Arch', 'SATD'] as Src[], dur: '6m 28s' },
]

export const trend = [
  { d: 'Mar 31', debt: 52, high: 15, cx: 33, smells: 16, cycles: 5, effort: 132 },
  { d: 'Apr 14', debt: 50, high: 14, cx: 32, smells: 15, cycles: 4, effort: 124 },
  { d: 'Apr 28', debt: 48, high: 13, cx: 31, smells: 14, cycles: 4, effort: 118 },
  { d: 'May 05', debt: 44, high: 12, cx: 28, smells: 11, cycles: 4, effort: 108 },
  { d: 'May 12', debt: 42, high: 11, cx: 24, smells: 8, cycles: 3, effort: 96 },
  { d: 'May 20', debt: 35, high: 6, cx: 11, smells: 2, cycles: 1, effort: 61 },
]

export const pipeline = [
  { k: 'Repository', s: 'Completed', op: 'Cloned northwind-eng/payment-service @ f91c20d', t: '00:12' },
  { k: 'Git History', s: 'Completed', op: '2,184 commits mined · churn, bug-fix, co-change', t: '01:48' },
  { k: 'SonarQube', s: 'Completed', op: '312 findings imported from Community Build', t: '02:31' },
  { k: 'Architecture', s: 'Running', op: 'Resolving dependency graph · 412 / 640 files', t: '01:09' },
  { k: 'SATD', s: 'Queued', op: 'Waiting for source scan', t: '—' },
  { k: 'Evidence Aggregation', s: 'Queued', op: 'Normalizing evidence per artifact', t: '—' },
  { k: 'Debt Assessment', s: 'Queued', op: '', t: '—' },
  { k: 'Risk / Impact / Effort', s: 'Queued', op: '', t: '—' },
  { k: 'Prioritization', s: 'Queued', op: '', t: '—' },
  { k: 'Snapshot', s: 'Queued', op: '', t: '—' },
]

export const evidence = [
  { src: 'Sonar' as Src, kind: 'observed', metric: 'Cognitive complexity', value: '24', artifact: 'PaymentService.java', ctx: 'AN-042 · f91c20d', contrib: 'High' },
  { src: 'Git' as Src, kind: 'historical', metric: 'Churn (90d)', value: '86 changes · +38%', artifact: 'PaymentService.java', ctx: 'Feb 20 – May 20', contrib: 'High' },
  { src: 'Git' as Src, kind: 'historical', metric: 'Bug-fix commits', value: '14 of 86', artifact: 'PaymentService.java', ctx: 'Message + issue-link heuristic', contrib: 'High' },
  { src: 'Arch' as Src, kind: 'structural', metric: 'Dependency cycle', value: 'CY-01 · 3 files', artifact: 'PaymentService.java', ctx: 'AN-042 graph', contrib: 'Medium' },
  { src: 'Sonar' as Src, kind: 'observed', metric: 'Code smells', value: '8', artifact: 'PaymentService.java', ctx: 'AN-042 · f91c20d', contrib: 'Medium' },
  { src: 'Git' as Src, kind: 'historical', metric: 'Co-change with', value: 'PaymentController.java (71%)', artifact: 'PaymentService.java', ctx: 'Last 400 commits', contrib: 'Medium' },
  { src: 'Sonar' as Src, kind: 'observed', metric: 'Duplicated lines', value: '6.4%', artifact: 'PaymentService.java', ctx: 'AN-042', contrib: 'Low' },
]
for (const debt of debts.filter((item) => item.id !== 'TD-101')) {
  if (debt.src.includes('Sonar')) evidence.push(
    { src: 'Sonar', kind: 'observed', metric: 'Cognitive complexity', value: String(debt.cx), artifact: debt.file, ctx: 'AN-042 · f91c20d', contrib: debt.risk === 'High' ? 'High' : 'Medium' },
    { src: 'Sonar', kind: 'observed', metric: 'Code smells', value: String(debt.smells), artifact: debt.file, ctx: 'AN-042 · f91c20d', contrib: 'Medium' },
  )
  if (debt.src.includes('Git')) evidence.push(
    { src: 'Git', kind: 'historical', metric: 'Churn (90d)', value: `${debt.churn} changes`, artifact: debt.file, ctx: 'Feb 20 – May 20', contrib: debt.risk === 'High' ? 'High' : 'Medium' },
    { src: 'Git', kind: 'historical', metric: 'Bug-fix commits', value: `${debt.bugfix} of ${debt.churn}`, artifact: debt.file, ctx: 'Message + issue-link heuristic', contrib: 'Medium' },
  )
  if (debt.src.includes('Arch')) evidence.push({ src: 'Arch', kind: 'structural', metric: debt.cycle ? 'Dependency cycle' : 'Dependency boundary', value: debt.cycle ? `${debt.cycle} · 3 files` : debt.status === 'Resolved' ? 'Cross-module cycle removed' : 'Query construction exposed to callers', artifact: debt.file, ctx: 'AN-042 graph', contrib: debt.cycle ? 'High' : 'Low' })
  if (debt.src.includes('SATD')) evidence.push({ src: 'SATD', kind: 'observed', metric: 'Self-admitted debt', value: debt.id === 'TD-102' ? 'FIXME: consolidate token expiry checks' : 'TODO: replace legacy rounding workaround', artifact: debt.file, ctx: 'AN-042 source comments', contrib: 'Medium' })
}

export function repositoryFilePath(file: string) {
  const module = debts.find((debt) => debt.file === file)?.module ?? ({
    'InvoiceMapper.java': 'payment/api', 'RetryPolicy.java': 'payment/core',
    'PaymentValidator.java': 'payment/core', 'LedgerRepository.java': 'payment/ledger',
    'OrderHandler.java': 'order/core', 'UserEntity.java': 'user/data',
  } as Record<string, string>)[file]
  return `src/main/java/${module ?? 'payment/core'}/${file}`
}

export const aiRecords = [
  { id: 'AI-118', intent: 'Why is this debt item high priority?', type: 'Priority explanation', artifact: 'PaymentService.java', snap: 'AN-042', when: 'May 20, 2026 — 14:32', src: ['Sonar', 'Git', 'Arch'] as Src[], status: 'Suggested', fb: 'Helpful' },
  { id: 'AI-117', intent: 'Summarize what changed since AN-041', type: 'Snapshot comparison', artifact: 'payment-service', snap: 'AN-042', when: 'May 20, 2026 — 14:40', src: ['Sonar', 'Git', 'Arch', 'SATD'] as Src[], status: 'Suggested', fb: '—' },
  { id: 'AI-112', intent: 'Suggest remediation for the PaymentService cycle', type: 'Remediation recommendation', artifact: 'PaymentService.java', snap: 'AN-041', when: 'May 12, 2026 — 11:05', src: ['Arch', 'Git'] as Src[], status: 'Suggested', fb: 'Helpful' },
  { id: 'AI-109', intent: 'Explain the AuthService FIXME comments', type: 'Debt interpretation', artifact: 'AuthService.java', snap: 'AN-041', when: 'May 12, 2026 — 10:21', src: ['SATD', 'Sonar'] as Src[], status: 'Suggested', fb: 'Not helpful' },
  { id: 'AI-104', intent: 'Where should I investigate first?', type: 'Investigation suggestion', artifact: 'payment-service', snap: 'AN-040', when: 'May 05, 2026 — 16:50', src: ['Git', 'Arch'] as Src[], status: 'Failed', fb: '—' },
]

export const activity = [
  { t: 'ANALYSIS', c: 'var(--accent)', m: 'Snapshot #AN-042 completed', d: 'f91c20d · 4 components · 6m 28s', w: 'May 20 · 14:32' },
  { t: 'AI', c: '#e8a6ff', m: 'AI explanation generated for PaymentService.java', d: 'Based on SonarQube, Git History, Architecture', w: 'May 20 · 14:32' },
  { t: 'COMPARISON', c: 'var(--low)', m: 'Snapshot #AN-041 compared with #AN-042', d: '42 → 35 debt candidates · 11 → 6 high risk · 3 → 1 cycles', w: 'May 20 · 14:41' },
  { t: 'VERIFICATION', c: 'var(--ok)', m: 'SessionCache.java re-analyzed', d: 'Arch cycle no longer detectable', w: 'May 20 · 14:36' },
  { t: 'REMEDIATION', c: 'var(--med)', m: 'TD-107 marked as Resolved', d: 'By Maryam Hendawyyy · verified in AN-042', w: 'May 20 · 14:50' },
  { t: 'ANALYSIS', c: 'var(--accent)', m: 'Snapshot #AN-041 completed', d: 'a81f32c · 4 components · 7m 03s', w: 'May 12 · 09:58' },
]

export const timelineRepos = repos
