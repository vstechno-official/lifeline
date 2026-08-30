// Vault lifecycle state machine: unknown -> checking -> (none | locked | unlocked).
// create() posts the passphrase once; create's own unlock triggers the session.

import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { api, ApiError } from '../lib/api'
import type { SimResult, State } from '../types'

export type VaultStatus = 'unknown' | 'checking' | 'none' | 'locked' | 'unlocked'

interface VaultContextValue {
  status: VaultStatus
  error: string | null
  setError: (m: string | null) => void
  state: State | null
  sim: SimResult | null
  create: (passphrase: string, anchorBalanceRupees: string) => Promise<void>
  unlock: (passphrase: string) => Promise<void>
  lock: () => void
  refresh: () => Promise<void>
}

const VaultContext = createContext<VaultContextValue | null>(null)

export function VaultProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<VaultStatus>('unknown')
  const [error, setError] = useState<string | null>(null)
  const [state, setState] = useState<State | null>(null)
  const [sim, setSim] = useState<SimResult | null>(null)
  const refresh = useCallback(async () => {
    const [st, tl] = await Promise.all([api.state(), api.timeline()])
    setState(st)
    setSim(tl)
  }, [])

  const unlock = useCallback(async (passphrase: string) => {
    try {
      await api.unlock(passphrase)
      setStatus('unlocked')
      setError(null)
      await refresh().catch(() => undefined)
    } catch (e) {
      if (e instanceof ApiError && e.status === 423) {
        setStatus('locked')
        throw new Error('Incorrect passphrase')
      }
      if (e instanceof ApiError && e.status === 409) setStatus('locked')
      throw e
    }
  }, [])

  const create = useCallback(
    async (passphrase: string, anchorBalanceRupees: string) => {
      const paise = Math.max(0, Math.round(parseFloat(anchorBalanceRupees || '0') * 100))
      try {
        await api.createVault(passphrase, paise)
      } catch (e) {
        if (e instanceof ApiError && e.status === 409) setStatus('locked')
        else {
          setStatus('none')
          throw e
        }
      }
      await unlock(passphrase)
    },
    [unlock],
  )

  const lock = useCallback(() => {
    void api.lock().catch(() => undefined)
    setState(null)
    setSim(null)
    setStatus('locked')
  }, [])

  useEffect(() => {
    let alive = true
    setStatus('checking')
    ;(async () => {
      try {
        const h = await api.health()
        if (!alive) return
        if (h.vault_exists && h.vault_unlocked) {
          setStatus('unlocked')
          await refresh().catch(() => undefined)
        } else if (h.vault_exists) {
          setStatus('locked')
        } else {
          setStatus('none')
        }
      } catch {
        if (alive) setStatus('none')
      }
    })()
    return () => {
      alive = false
    }
  }, [refresh])

  return (
    <VaultContext.Provider
      value={{ status, error, setError, state, sim, create, unlock, lock, refresh }}
    >
      {children}
    </VaultContext.Provider>
  )
}

export function useVault(): VaultContextValue {
  const ctx = useContext(VaultContext)
  if (!ctx) throw new Error('useVault outside provider')
  return ctx
}
