import { useCallback, useEffect, useRef, useState } from 'react'
import { agentFetch } from '../modules/settings/agentFetch'
import { isActive, isWork, stopWork, type Work } from '../modules/settings/work'

/**
 * The works in progress: loaded on mount, then kept current by the `work` Mercure stream,
 * whose messages the caller hands to `receive`. A work that is no longer active leaves the list.
 */
export function useWorks() {
  const [works, setWorks] = useState<Work[]>([])
  const worksRef = useRef<Work[]>([])

  const commit = useCallback((next: Work[]) => {
    worksRef.current = next
    setWorks(next)
  }, [])

  const upsert = useCallback(
    (incoming: Work) => {
      const current = worksRef.current
      if (!isActive(incoming)) {
        if (current.some((w) => w.id === incoming.id)) commit(current.filter((w) => w.id !== incoming.id))
        return
      }
      commit(
        current.some((w) => w.id === incoming.id)
          ? current.map((w) => (w.id === incoming.id ? incoming : w))
          : [...current, incoming],
      )
    },
    [commit],
  )

  useEffect(() => {
    let cancelled = false
    void (async () => {
      try {
        const res = await agentFetch('/work?status=active')
        if (!res.ok || cancelled) return
        const data: unknown = await res.json()
        if (!Array.isArray(data) || cancelled) return
        data.filter(isWork).forEach(upsert)
      } catch {
        // The line is an addition to the chat: no list is not an error to show.
      }
    })()
    return () => {
      cancelled = true
    }
  }, [upsert])

  const receive = useCallback(
    (data: unknown): boolean => {
      if (!isWork(data)) return false
      upsert(data)
      return true
    },
    [upsert],
  )

  const stop = useCallback(
    async (id: string) => {
      if (await stopWork(id)) commit(worksRef.current.filter((w) => w.id !== id))
    },
    [commit],
  )

  return { works, receive, stop }
}
