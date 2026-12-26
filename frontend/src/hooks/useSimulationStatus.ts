/**
 * useSimulationStatus hook
 * Polls the backend simulation status at a given interval.
 */

import { useState, useEffect, useRef } from 'react'
import { getSimulationStatus, type SimulationStatus } from '../api/client'

export function useSimulationStatus(intervalMs = 1000) {
  const [status, setStatus] = useState<SimulationStatus | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [connected, setConnected] = useState(false)
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const fetch = async () => {
    try {
      const res = await getSimulationStatus()
      setStatus(res.data)
      setConnected(true)
      setError(null)
    } catch (err: any) {
      setError(err?.message ?? 'Backend unreachable')
      setConnected(false)
    }
  }

  useEffect(() => {
    fetch()
    intervalRef.current = setInterval(fetch, intervalMs)
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current)
    }
  }, [intervalMs])

  return { status, error, connected }
}
