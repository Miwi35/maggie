import { describe, expect, test } from 'vitest'
import { monthPeriodEvents } from './monthPeriodEvents'
import type { Period } from './periodsApi'

const agendas = [{ id: '/api/agendas/a', color: '#336699' }]
const base = { id: 'p1', name: 'Vacances', agenda: '/api/agendas/a' }

describe('monthPeriodEvents', () => {
  test('an all-day period keeps its excluded end', () => {
    const period: Period = { ...base, allDay: true, startDate: '2037-01-14', endDate: '2037-01-17' }

    const [bar] = monthPeriodEvents([period], agendas)

    expect(bar).toMatchObject({ allDay: true, start: '2037-01-14', end: '2037-01-17', title: 'Vacances' })
    expect(bar.extendedProps).toEqual({ periodId: 'p1', agendaColor: '#336699' })
  })

  test('a timed period covers its start and end days', () => {
    const period: Period = { ...base, allDay: false, startAt: new Date(2037, 0, 14, 18).toISOString(), endAt: new Date(2037, 0, 16, 9).toISOString() }

    const [bar] = monthPeriodEvents([period], agendas)

    expect(bar).toMatchObject({ start: '2037-01-14', end: '2037-01-17' })
  })

  test('ids never collide with events', () => {
    const bars = monthPeriodEvents([{ ...base, allDay: true, startDate: '2037-01-14', endDate: '2037-01-15' }], agendas)

    expect(String(bars[0].id)).toMatch(/^period:/)
  })
})
