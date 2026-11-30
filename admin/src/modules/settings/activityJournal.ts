/** One line of `GET /agent/activity` (MAG-1084): a turn of Maggie, what authorized it and what it cost. */
export type Trigger = 'message' | 'proaction' | 'planning' | 'night'

export type Authorization =
  | { kind: 'owner_message'; text: string }
  | { kind: 'instruction'; text: string | null }
  | { kind: 'instructions'; count: number }
  | { kind: 'night' }
  | { kind: 'none' }

export interface ActivityModel {
  model: string
  label: string
  tokens: number
  costEur: number
}

export interface ActivityCall {
  name: string
  count: number
  error: string | null
}

export interface ActivityEntry {
  id: string
  kind: string
  trigger: Trigger
  status: 'completed' | 'failed'
  day: string
  startedAt: string | null
  durationMs: number
  error: string | null
  what: string
  authorizedBy: Authorization
  tokens: number
  costEur: number
  models: ActivityModel[]
  calls: ActivityCall[]
  instructions?: number
  scheduled?: Array<{ summary: string | null; scheduledAt: string | null }>
}

export interface ActivityDay {
  day: string
  turns: number
  tokens: number
  costEur: number
}

export interface Activity {
  days: ActivityDay[]
  entries: ActivityEntry[]
}

const comma = (value: number) => value.toFixed(1).replace('.', ',')

export function formatDuration(ms: number): string {
  if (ms < 1000) return `${Math.round(ms)} ms`
  if (ms < 60_000) return `${comma(ms / 1000)} s`
  const seconds = Math.round(ms / 1000)
  return `${Math.floor(seconds / 60)} min ${String(seconds % 60).padStart(2, '0')}`
}

export function formatTokens(tokens: number): string {
  if (tokens < 1000) return String(tokens)
  if (tokens < 10_000) return `${comma(tokens / 1000).replace(',0', '')} k`
  return `${Math.round(tokens / 1000)} k`
}

export function formatEuros(euros: number): string {
  return `${euros.toFixed(2).replace('.', ',')} €`
}

/** « Lundi 30 novembre » from the day the agent wrote (`YYYY-MM-DD`), on the user's own wall clock. */
export function dayTitle(day: string): string {
  const [year, month, date] = day.split('-').map(Number)
  if (!year || !month || !date) return day
  const title = new Date(Date.UTC(year, month - 1, date, 12)).toLocaleDateString('fr-FR', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    timeZone: 'UTC',
  })
  return title.charAt(0).toUpperCase() + title.slice(1)
}

export function formatTime(iso: string | null): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
}

export function authorizedLabel(authorized: Authorization): string {
  switch (authorized.kind) {
    case 'owner_message':
      return `votre message « ${authorized.text} »`
    case 'instruction':
      return authorized.text ? `consigne « ${authorized.text} »` : '1 consigne'
    case 'instructions':
      return `${authorized.count} consigne${authorized.count > 1 ? 's' : ''}`
    case 'night':
      return 'entretien de nuit'
    default:
      return ''
  }
}

export interface CallSegment {
  text: string
  error: string | null
}

const PLANNING_READ_TOOL = 'list_instructions'
const PLANNING_SCHEDULE_TOOL = 'schedule_proaction'

const toolSegment = (call: ActivityCall): CallSegment => {
  const text = call.count > 1 ? `${call.name} ×${call.count}` : call.name
  return { text: call.error ? `${text} — ${call.error}` : text, error: call.error }
}

/** The calls of a turn, one segment each; a planning says what it read and what it scheduled. */
export function callSegments(entry: ActivityEntry): CallSegment[] {
  if (entry.trigger !== 'planning') return entry.calls.map(toolSegment)

  const read = entry.instructions ?? 0
  const scheduled = entry.scheduled ?? []
  const others = entry.calls.filter((c) => c.name !== PLANNING_READ_TOOL && c.name !== PLANNING_SCHEDULE_TOOL)
  const segments: CallSegment[] = [{ text: `Lu ${read} consigne${read > 1 ? 's' : ''}`, error: null }, ...others.map(toolSegment)]
  const failed = entry.calls.filter((c) => (c.name === PLANNING_READ_TOOL || c.name === PLANNING_SCHEDULE_TOOL) && c.error)
  segments.push(...failed.map(toolSegment))
  if (scheduled.length > 0) {
    const list = scheduled.map((s) => `${s.summary ?? 'Proaction'} ${formatTime(s.scheduledAt)}`).join(', ')
    segments.push({ text: `programmé ${scheduled.length} proaction${scheduled.length > 1 ? 's' : ''} (${list})`, error: null })
  }
  return segments
}

export function callsLine(entry: ActivityEntry): string {
  return callSegments(entry)
    .map((s) => s.text)
    .join(' · ')
}
