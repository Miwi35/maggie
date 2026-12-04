import { describe, test, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { AgentSettings } from './AgentSettings'

let query = ''
const setSearchParams = vi.fn()

const notify = vi.fn()
vi.mock('react-admin', () => ({ useNotify: () => notify }))
vi.mock('react-router-dom', () => ({
  useSearchParams: () => [new URLSearchParams(query), setSearchParams],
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
    setSearchParams.mockClear()
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify([]))))
  })

  test('the tabs follow the mock-up order', async () => {
    render(<AgentSettings />)
    expect((await screen.findAllByRole('tab')).map((t) => t.textContent)).toEqual([
      'Personnalité',
      'Travaux',
      'Journal',
      'Compétences',
      'Consignes',
      'Proactions',
      'Mémoire',
    ])
  })

  test('Instructions is now called Consignes', async () => {
    render(<AgentSettings />)
    await screen.findByRole('tab', { name: 'Consignes' })
    expect(screen.queryByRole('tab', { name: 'Instructions' })).not.toBeInTheDocument()
    expect(await screen.findByRole('tab', { name: 'Consignes' })).toBeInTheDocument()
  })

  test('a ?tab= change while mounted switches the tab', async () => {
    query = 'tab=consignes'
    const { rerender } = render(<AgentSettings />)
    expect(await screen.findByRole('tab', { name: 'Consignes', selected: true })).toBeInTheDocument()
    query = 'tab=travaux'
    rerender(<AgentSettings />)
    expect(await screen.findByRole('tab', { name: 'Travaux', selected: true })).toBeInTheDocument()
    expect(screen.getByTestId('work-tab')).toBeInTheDocument()
  })

  test('clicking a tab writes ?tab= so the work line can reopen Travaux', async () => {
    query = 'tab=travaux'
    render(<AgentSettings />)
    fireEvent.click(await screen.findByRole('tab', { name: 'Consignes' }))
    expect(setSearchParams).toHaveBeenCalledWith({ tab: 'consignes' })
  })

  test('?tab=travaux opens the Travaux tab', async () => {
    query = 'tab=travaux'
    render(<AgentSettings />)
    expect(await screen.findByRole('tab', { name: 'Travaux' })).toHaveAttribute('aria-selected', 'true')
    expect(await screen.findByTestId('work-tab')).toBeInTheDocument()
  })

  test.each([
    ['personnalite', 'Personnalité'],
    ['competences', 'Compétences'],
    ['consignes', 'Consignes'],
    ['proactions', 'Proactions'],
    ['memoire', 'Mémoire'],
  ])('?tab=%s opens its tab', async (key, label) => {
    query = `tab=${key}`
    render(<AgentSettings />)
    expect(await screen.findByRole('tab', { name: label })).toHaveAttribute('aria-selected', 'true')
  })

  test('an unknown key falls back to Personnalité', async () => {
    query = 'tab=nope'
    render(<AgentSettings />)
    expect(await screen.findByRole('tab', { name: 'Personnalité' })).toHaveAttribute('aria-selected', 'true')
  })

  test('?tab=journal&turn= still unfolds the turn', async () => {
    query = 'tab=journal&turn=t1'
    render(<AgentSettings />)
    expect(await screen.findByTestId('journal')).toHaveTextContent('t1')
  })
})
