const KEY = 'maggie.calendar.visibility'

export type CalendarVisibility = { hidden: string[]; showPeriods: boolean }

/** What the owner unticked on the agenda page, remembered per browser; `null` when nothing usable is stored. */
export function readCalendarVisibility(): CalendarVisibility | null {
  try {
    const raw = localStorage.getItem(KEY)
    if (!raw) return null
    const parsed: unknown = JSON.parse(raw)
    if (typeof parsed !== 'object' || parsed === null) return null
    const { hidden, showPeriods } = parsed as Record<string, unknown>
    if (!Array.isArray(hidden) || typeof showPeriods !== 'boolean') return null

    return { hidden: hidden.filter((v): v is string => typeof v === 'string'), showPeriods }
  } catch {
    return null
  }
}

export function writeCalendarVisibility(v: CalendarVisibility): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(v))
  } catch {
    // Storage full or blocked: the choice is simply forgotten on reload.
  }
}
