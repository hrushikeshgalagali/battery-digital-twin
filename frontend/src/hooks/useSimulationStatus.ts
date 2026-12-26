/** Serial polling: avoid overlapping requests and state updates after unmount. */
import { useState, useEffect } from 'react'
import { getSimulationStatus, type SimulationStatus } from '../api/client'

export function useSimulationStatus(intervalMs = 1000) {
  const [status, setStatus] = useState<SimulationStatus | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [connected, setConnected] = useState(false)

  useEffect(() => {
    let cancelled = false
    let timer: ReturnType<typeof setTimeout> | undefined
    const poll = async () => {
      try {
        const res = await getSimulationStatus()
        if (!cancelled) {
          setStatus(res.data)
          setConnected(true)
          setError(null)
        }
      } catch (err: any) {
        if (!cancelled) {
          setError(err?.message ?? 'Backend unreachable')
          setConnected(false)
        }
      } finally {
        if (!cancelled) timer = setTimeout(poll, intervalMs)
      }
    }
    void poll()
    return () => {
      cancelled = true
      if (timer !== undefined) clearTimeout(timer)
    }
  }, [intervalMs])

  return { status, error, connected }
}
