import { describe, test, expect } from 'vitest'
import { authorizedLabel, callsLine, dayTitle, formatDuration, formatEuros, formatTokens, type ActivityEntry } from './activityJournal'

const BASE: ActivityEntry = {
  id: 'a',
  kind: 'planning',
  trigger: 'planning',
  status: 'completed',
  day: '2026-11-30',
  startedAt: null,
  durationMs: 1000,
  error: null,
  what: '',
  authorizedBy: { kind: 'none' },
  tokens: 0,
  costEur: 0,
  models: [],
  calls: [],
}

describe('activityJournal', () => {
  test('formats durations like the mock-up', () => {
    expect(formatDuration(6100)).toBe('6,1 s')
    expect(formatDuration(112_000)).toBe('1 min 52')
    expect(formatDuration(450)).toBe('450 ms')
  })

  test('formats tokens and euros', () => {
    expect(formatTokens(41_200)).toBe('41 k')
    expect(formatTokens(612_000)).toBe('612 k')
    expect(formatTokens(800)).toBe('800')
    expect(formatEuros(0.12)).toBe('0,12 €')
    expect(formatEuros(1.84)).toBe('1,84 €')
  })

  test('titles a day in full', () => {
    expect(dayTitle('2026-11-30')).toBe('Lundi 30 novembre')
  })

  test('labels what authorized a turn', () => {
    expect(authorizedLabel({ kind: 'owner_message', text: 'Salut' })).toBe('votre message « Salut »')
    expect(authorizedLabel({ kind: 'instruction', text: 'Digest' })).toBe('consigne « Digest »')
    expect(authorizedLabel({ kind: 'instructions', count: 3 })).toBe('3 consignes')
    expect(authorizedLabel({ kind: 'instructions', count: 1 })).toBe('1 consigne')
    expect(authorizedLabel({ kind: 'night' })).toBe('entretien de nuit')
    expect(authorizedLabel({ kind: 'none' })).toBe('')
  })

  test('writes the calls line of a planning', () => {
    const line = callsLine({
      ...BASE,
      instructions: 2,
      calls: [
        { name: 'list_instructions', count: 1, error: null },
        { name: 'get_events', count: 2, error: null },
        { name: 'schedule_proaction', count: 1, error: null },
      ],
      scheduled: [{ summary: 'Point du soir', scheduledAt: '2026-11-30T23:00:00' }],
    })
    expect(line).toBe('Lu 2 consignes · get_events ×2 · programmé 1 proaction (Point du soir 23:00)')
  })

  test('lists the tools of another turn, with ×n', () => {
    const line = callsLine({
      ...BASE,
      trigger: 'message',
      calls: [
        { name: 'get_events', count: 3, error: null },
        { name: 'create_task', count: 1, error: null },
      ],
    })
    expect(line).toBe('get_events ×3 · create_task')
  })
})
