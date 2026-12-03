import { describe, test, expect } from 'vitest'
import { subtitle, turnLabel, versionDate, type RuleVersions } from './ruleVersions'

const rule = (kind: 'skill' | 'instruction', snapshot: Record<string, unknown>): RuleVersions => ({
  kind,
  key: 'k',
  activeVersion: 3,
  versions: [{ version: 3, snapshot, author: 'owner', motivatedBy: [], revertOf: null, note: null, createdAt: '2026-11-21T08:30:00' }],
})

describe('ruleVersions', () => {
  test('labels a version date', () => {
    expect(versionDate('2026-11-21T08:30:00')).toBe('21 nov.')
  })

  test('labels a turn with its day and time', () => {
    expect(turnLabel('2026-11-21T08:30:00')).toBe('tour du 21 nov. 8:30')
  })

  test('writes the subtitle of a learned skill, an instruction and a preference', () => {
    expect(subtitle(rule('skill', {}))).toBe('Compétence apprise · version 3 active depuis le 21 nov.')
    expect(subtitle(rule('instruction', { kind: 'planning' }))).toBe('Consigne · version 3 active depuis le 21 nov.')
    expect(subtitle(rule('instruction', { kind: 'skill', skill: 'digest' }))).toBe(
      'Préférence de « digest » · version 3 active depuis le 21 nov.',
    )
  })
})
