import { describe, test, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { AgentSettings } from './AgentSettings'

let query = ''

vi.mock('react-admin', () => ({ useNotify: () => vi.fn() }))
vi.mock('react-router-dom', () => ({
  useSearchParams: () => [new URLSearchParams(query), vi.fn()],
}))
vi.mock('./ActivityJournal', () => ({
  ActivityJournal: ({ focusTurn }: { focusTurn?: string }) => <div data-testid="journal">{focusTurn ?? 'no turn'}</div>,
}))
vi.mock('./WorkTab', () => ({ WorkTab: () => <div data-testid="work-tab" /> }))
vi.mock('./MemorySettings', () => ({ MemorySettings: () => <div data-testid="memory-tab" /> }))

class SilentEventSource {
  onmessage: ((event: MessageEvent) => void) | null = null
  close = vi.fn()
}
vi.stubGlobal('EventSource', SilentEventSource)

describe('AgentSettings — tabs', () => {
  beforeEach(() => {
    query = ''
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify([]))))
  })

  test('the tabs follow the mock-up order', () => {
    render(<AgentSettings />)
    expect(screen.getAllByRole('tab').map((t) => t.textContent)).toEqual([
      'Personnalité',
      'Travaux',
      'Journal',
      'Compétences',
      'Consignes',
      'Proactions',
      'Mémoire',
    ])
  })

  test('Instructions is now called Consignes', () => {
    render(<AgentSettings />)
    expect(screen.queryByRole('tab', { name: 'Instructions' })).not.toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Consignes' })).toBeInTheDocument()
  })

  test('?tab=travaux opens the Travaux tab', () => {
    query = 'tab=travaux'
    render(<AgentSettings />)
    expect(screen.getByRole('tab', { name: 'Travaux' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByTestId('work-tab')).toBeInTheDocument()
  })

  test.each([
    ['personnalite', 'Personnalité'],
    ['competences', 'Compétences'],
    ['consignes', 'Consignes'],
    ['proactions', 'Proactions'],
    ['memoire', 'Mémoire'],
  ])('?tab=%s opens its tab', (key, label) => {
    query = `tab=${key}`
    render(<AgentSettings />)
    expect(screen.getByRole('tab', { name: label })).toHaveAttribute('aria-selected', 'true')
  })

  test('an unknown key falls back to Personnalité', () => {
    query = 'tab=nope'
    render(<AgentSettings />)
    expect(screen.getByRole('tab', { name: 'Personnalité' })).toHaveAttribute('aria-selected', 'true')
  })

  test('?tab=journal&turn= still unfolds the turn', () => {
    query = 'tab=journal&turn=t1'
    render(<AgentSettings />)
    expect(screen.getByTestId('journal')).toHaveTextContent('t1')
  })
})
