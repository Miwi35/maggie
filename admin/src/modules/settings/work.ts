import { agentFetch } from './agentFetch'

export type WorkStatus = 'running' | 'waiting' | 'done' | 'stopped' | 'failed'

/** A background work of Maggie's — the agent's `Work.to_dict()` (MAG-1081). */
export interface Work {
  id: string
  title: string
  status: WorkStatus
  now?: string | null
  steps?: Array<{ label: string; done: boolean }> | null
  waitingFor?: string | null
  nextCheck?: string | null
  report?: string | null
  question?: string | null
  messageId?: string | null
  answerMessageId?: string | null
  createdAt: string
  finishedAt?: string | null
}

export function isWork(value: unknown): value is Work {
  if (typeof value !== 'object' || value === null) return false
  const v = value as Record<string, unknown>
  return typeof v.id === 'string' && typeof v.title === 'string' && typeof v.status === 'string' && 'createdAt' in v
}

export function isActive(work: Pick<Work, 'status'>): boolean {
  return work.status === 'running' || work.status === 'waiting'
}

/** « 2 étapes sur 4 », or null when the work has no steps. */
export function stepsLine(work: Pick<Work, 'steps'>): string | null {
  const steps = work.steps ?? []
  if (steps.length === 0) return null
  const done = steps.filter((s) => s.done).length
  return `${done} ${done > 1 ? 'étapes' : 'étape'} sur ${steps.length}`
}

const dayStart = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()

/** « hier 18:40 », « demain 9:00 », « ven. 27 nov. » (a date further than a day away). */
export function formatWorkDate(iso: string | null | undefined, now: Date = new Date()): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  const diff = Math.round((dayStart(date) - dayStart(now)) / 86_400_000)
  const time = `${date.getHours()}:${String(date.getMinutes()).padStart(2, '0')}`
  if (diff === 0) return `aujourd'hui ${time}`
  if (diff === -1) return `hier ${time}`
  if (diff === 1) return `demain ${time}`
  return new Intl.DateTimeFormat('fr-FR', { weekday: 'short', day: 'numeric', month: 'short' }).format(date)
}

/** « 26 nov. », the day a work was opened. */
export function formatOpenedDate(iso: string): string {
  return new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short' }).format(new Date(iso))
}

/** Stops a work; a 409 means it was already over, which is what the caller wanted. */
export async function stopWork(id: string): Promise<boolean> {
  try {
    const res = await agentFetch(`/work/${id}/stop`, { method: 'POST' })
    return res.ok || res.status === 409
  } catch {
    return false
  }
}
