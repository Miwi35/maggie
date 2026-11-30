import { describe, test, expect, beforeEach } from 'vitest'
import { readCalendarVisibility, writeCalendarVisibility } from './calendarVisibility'

describe('calendarVisibility', () => {
  beforeEach(() => localStorage.clear())

  test('returns null when nothing is stored', () => {
    expect(readCalendarVisibility()).toBeNull()
  })

  test('returns null on unreadable json', () => {
    localStorage.setItem('maggie.calendar.visibility', '{broken')
    expect(readCalendarVisibility()).toBeNull()
  })

  test('returns null on a stored value of the wrong shape', () => {
    localStorage.setItem('maggie.calendar.visibility', JSON.stringify({ hidden: 'x' }))
    expect(readCalendarVisibility()).toBeNull()
  })

  test('round-trips hidden ids and showPeriods', () => {
    writeCalendarVisibility({ hidden: ['01A', '__tasks__'], showPeriods: false })
    expect(readCalendarVisibility()).toEqual({ hidden: ['01A', '__tasks__'], showPeriods: false })
  })
})
