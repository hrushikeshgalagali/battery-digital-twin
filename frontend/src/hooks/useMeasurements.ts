/**
 * useMeasurements hook
 * Polls live measurements from backend and maintains a rolling history.
 */

import { useState, useEffect, useRef } from 'react'
import { getMeasurements, type MeasurementPoint } from '../api/client'

const MAX_POINTS = 600

export function useMeasurements(intervalMs = 1000, enabled = true) {
  const [points, setPoints] = useState<MeasurementPoint[]>([])
  const [error, setError] = useState<string | null>(null)
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const fetch = async () => {
    try {
      const res = await getMeasurements(MAX_POINTS)
      setPoints(res.data)
      setError(null)
    } catch (err: any) {
      setError(err?.message ?? 'Failed to fetch measurements')
    }
  }

  useEffect(() => {
    if (!enabled) return
    fetch()
    intervalRef.current = setInterval(fetch, intervalMs)
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current)
    }
  }, [intervalMs, enabled])

  return { points, error }
}
