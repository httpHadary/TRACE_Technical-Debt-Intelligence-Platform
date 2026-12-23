import { usePrototype } from "./Prototype"
import { getRepositoryData } from "./catalog"
import { useMemo } from "react"
import type { DebtStatus } from "./data"

export default function useRepositoryData() {
  const { store } = usePrototype()
  const dataset = getRepositoryData(store.analysis.target)
  return useMemo(() => ({
    ...dataset,
    debts: dataset.debts.map(debt => {
      const plan = store.plans[debt.id]
      const status: DebtStatus = plan === "Verified" ? "Resolved"
        : plan === "Planned" ? "Planned"
        : plan === "In progress" || plan === "Ready for verification" ? "In Progress"
        : plan === "Not started" ? "Detected" : debt.status
      return { ...debt, status }
    }),
  }), [dataset, store.plans])
}
