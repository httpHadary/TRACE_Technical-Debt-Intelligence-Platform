import { useState, useEffect } from "react"
import { useNavigate } from "react-router"
import { LogOut, WifiOff, RefreshCw } from "lucide-react"
import { Button, Dialog } from "./ui"
import { usePrototype } from "./Prototype"
import { logoutSession } from "./api/trackA"
import { useRepositoryData } from "./RepositoryData"
import { hasServiceConnection } from "./integration"

export function LogoutAction({ compact = false }: { compact?: boolean }) {
  const [confirm, setConfirm] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const { logout } = usePrototype()
  const navigate = useNavigate()
  return (
    <>
      <Button
        size="sm"
        variant="tertiary"
        className={compact ? undefined : "w-full justify-start"}
        onClick={() => {
          setError("")
          setConfirm(true)
        }}
      >
        <LogOut size={16} />
        <span className={compact ? "sr-only" : undefined}>Logout</span>
      </Button>
      {confirm && (
        <Dialog
          title="Log out of TRACE?"
          onClose={() => setConfirm(false)}
        >
          <p className="mb-5 text-sm text-fg2">
            You will be returned to the TRACE home page.
          </p>
          {error && (
            <p role="alert" className="mb-3 text-high">
              {error}
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              loading={busy}
              onClick={async () => {
                setError("")
                setBusy(true)
                try {
                  if (hasServiceConnection) await logoutSession()
                  logout()
                  setConfirm(false)
                  navigate("/", { replace: true })
                } catch (failure) {
                  setError(failure instanceof Error
                    ? failure.message
                    : "Logout unavailable. Retry to securely end your session.")
                } finally {
                  setBusy(false)
                }
              }}
            >
              Logout
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setConfirm(false)}
            >
              Keep working
            </Button>
          </div>
        </Dialog>
      )}
    </>
  )
}

export function ConnectionState({ preview = false }: { preview?: boolean }) {
  const { repository } = useRepositoryData()
  const [offline, setOffline] = useState(!navigator.onLine)
  const [retrying, setRetrying] = useState(false)
  useEffect(() => {
    const update = () => setOffline(!navigator.onLine)
    window.addEventListener("online", update)
    window.addEventListener("offline", update)
    return () => {
      window.removeEventListener("online", update)
      window.removeEventListener("offline", update)
    }
  }, [])
  if (!offline && !preview) return null
  return (
    <div
      role="status"
      className="flex flex-wrap items-center gap-3 border-b border-med/30 bg-med/5 px-5 py-3"
    >
      <WifiOff size={18} className="text-med" />
      <div className="min-w-0 flex-1">
        <div className="text-sm font-semibold">
          Connection unavailable{preview ? " · preview state" : ""}
        </div>
        <p className="text-xs text-fg2">
          Cached snapshot {repository.snapshot} · {repository.last} · information may be
          outdated
        </p>
        {retrying && (
          <p className="mt-1 text-xs text-fg2">
            {navigator.onLine
              ? "Browser connection available — synchronization service unavailable"
              : "Still offline — reconnect your device, then retry"}
          </p>
        )}
      </div>
      <Button
        variant="secondary"
        size="sm"
        onClick={() => {
          setRetrying(true)
          setOffline(!navigator.onLine)
        }}
      >
        <RefreshCw size={14} />
        Retry
      </Button>
    </div>
  )
}
