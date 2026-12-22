import { createContext, useContext, type ReactNode } from "react"
import { getRepositoryData } from "./catalog"
import type { PlanState } from "./Prototype"
import type { DebtStatus } from "./data"

const RepositoryContext = createContext(getRepositoryData("payment-service"))
export const useRepositoryData = () => useContext(RepositoryContext)
export default function RepositoryDataProvider({ name, children, plans }: {
  name: string
  children: ReactNode
  plans: Record<string, PlanState>
}) {
  const data = getRepositoryData(name)
  const debts = data.debts.map((debt) => {
    const plan = plans[debt.id]
    const status: DebtStatus = plan === "Verified" ? "Resolved"
      : plan === "Planned" ? "Planned"
      : plan === "In progress" || plan === "Ready for verification" ? "In Progress"
      : plan === "Not started" ? "Detected" : debt.status
    return { ...debt, status }
  })
  return <RepositoryContext.Provider value={{ ...data, debts }}>{children}</RepositoryContext.Provider>
}
