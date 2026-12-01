import type { EventInput } from '@fullcalendar/core'
import { addDays } from '../../dates'
import { periodDays } from './periodsApi'
import type { Period } from './periodsApi'
import type { BandAgenda } from './WeekPeriodBands'

export const PERIOD_EVENT_PREFIX = 'period:'

/** The periods as all-day bars for FullCalendar's month grid; the end is excluded, as an event's (MAG-382). */
export function monthPeriodEvents(periods: Period[], agendas: BandAgenda[]): EventInput[] {
  return periods.flatMap((period, index) => {
    const days = periodDays(period)
    if (!days) return []
    const agendaColor = agendas.find((a) => String(a.id) === period.agenda)?.color ?? undefined

    return [
      {
        id: `${PERIOD_EVENT_PREFIX}${period.id}:${days.first}:${index}`,
        title: period.name,
        start: days.first,
        end: addDays(days.last, 1),
        allDay: true,
        display: 'block',
        editable: false,
        classNames: ['maggie-period'],
        extendedProps: { periodId: period.id, agendaColor },
      },
    ]
  })
}
