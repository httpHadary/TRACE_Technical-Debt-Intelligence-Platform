import { useSyncExternalStore } from "react"

const storageKey = "trace:selected-analysis-id"
const listeners = new Set<() => void>()

function readId(): number | null {
  try {
    const value = sessionStorage.getItem(storageKey)
    if (!value) return null
    const id = Number(value)
    return Number.isSafeInteger(id) && id > 0 ? id : null
  } catch { return null }
}

let selectedId = readId()

export function selectAnalysis(id: number | null) {
  if (id !== null && (!Number.isSafeInteger(id) || id <= 0))
    throw new Error("The backend returned an invalid analysis ID.")
  selectedId = id
  try {
    if (id === null) sessionStorage.removeItem(storageKey)
    else sessionStorage.setItem(storageKey, String(id))
  } catch { /* Selection remains available in memory if storage is unavailable. */ }
  listeners.forEach((listener) => listener())
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => { listeners.delete(listener) }
}

export function useSelectedAnalysisId() {
  return useSyncExternalStore(subscribe, () => selectedId, () => null)
}
