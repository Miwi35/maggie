import { describe, test, expect, vi, afterEach } from 'vitest'
import { formatWorkDate, stepsLine, stopWork } from './work'

afterEach(() => vi.unstubAllGlobals())

describe('work', () => {
  test('stepsLine counts the done steps', () => {
    const steps = [
      { label: 'a', done: true },
      { label: 'b', done: true },
      { label: 'c', done: false },
      { label: 'd', done: false },
    ]
    expect(stepsLine({ steps })).toBe('2 étapes sur 4')
    expect(stepsLine({ steps: [] })).toBeNull()
    expect(stepsLine({ steps: null })).toBeNull()
  })

  test('formatWorkDate says hier, demain or the date', () => {
    const now = new Date(2026, 10, 30, 12, 0)
    expect(formatWorkDate(new Date(2026, 10, 29, 18, 40).toISOString(), now)).toBe('hier 18:40')
    expect(formatWorkDate(new Date(2026, 11, 1, 9, 0).toISOString(), now)).toBe('demain 9:00')
    expect(formatWorkDate(new Date(2026, 10, 27, 10, 0).toISOString(), now)).toMatch(/^ven\.? 27 nov\.?$/)
    expect(formatWorkDate(null, now)).toBe('—')
  })

  test('stopWork treats a 409 as done', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 409 })))
    expect(await stopWork('w1')).toBe(true)
    vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 500 })))
    expect(await stopWork('w1')).toBe(false)
  })
})
