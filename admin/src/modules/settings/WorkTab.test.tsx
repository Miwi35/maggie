import { describe, test, expect, vi, beforeEach, afterEach } from 'vitest'
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { WorkTab } from './WorkTab'

class MockEventSource {
  static instances: MockEventSource[] = []
  onmessage: ((event: MessageEvent) => void) | null = null
  close = vi.fn()
  constructor(public url: string) {
    MockEventSource.instances.push(this)
  }
}

const inDays = (days: number, hour: number) => {
  const d = new Date()
  d.setDate(d.getDate() + days)
  d.setHours(hour, 0, 0, 0)
  return d.toISOString()
}

const running = {
  id: 'w1',
  title: 'Repas de la semaine',
  status: 'running',
  now: 'Je compare les trois magasins',
  steps: [
    { label: 'a', done: true },
    { label: 'b', done: true },
    { label: 'c', done: false },
    { label: 'd', done: false },
  ],
  createdAt: '2026-11-26T09:00:00Z',
}
const waiting = {
  id: 'w2',
  title: 'Remboursement de la mutuelle',
  status: 'waiting',
  waitingFor: 'Le virement sur le compte courant',
  nextCheck: inDays(1, 9),
  createdAt: '2026-11-26T09:00:00Z',
}
const done = {
  id: 'w3',
  title: 'Tri des tâches',
  status: 'done',
  report: 'Menus et liste prêts.',
  question: 'Je supprime les anciennes ?',
  createdAt: '2026-11-20T09:00:00Z',
  finishedAt: inDays(-1, 18),
}

function stubFetch(active: unknown[], finished: unknown[], stopStatus = 200) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === 'POST') return new Response('{}', { status: stopStatus })
    return new Response(JSON.stringify(url.includes('status=finished') ? finished : active))
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

describe('WorkTab (MAG-1091)', () => {
  beforeEach(() => {
    MockEventSource.instances = []
    vi.stubGlobal('EventSource', MockEventSource)
    localStorage.setItem('user', JSON.stringify({ id: 'u1' }))
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    localStorage.clear()
  })

  test('lists the works in progress with their state, wait and next check', async () => {
    stubFetch([running, waiting], [])
    render(<WorkTab />)

    const rows = await screen.findAllByTestId('work-row')
    expect(within(rows[0]).getByText('2 étapes sur 4 · je compare les trois magasins')).toBeInTheDocument()
    expect(within(rows[0]).getByText('En cours')).toBeInTheDocument()
    expect(within(rows[0]).getByText('—')).toBeInTheDocument()
    expect(within(rows[1]).getByText(/^ouvert le 26 nov\.?$/)).toBeInTheDocument()
    expect(within(rows[1]).getByText('En attente')).toBeInTheDocument()
    expect(within(rows[1]).getByText('Le virement sur le compte courant')).toBeInTheDocument()
    expect(within(rows[1]).getByText('demain 9:00')).toBeInTheDocument()
  })

  test('lists the finished works with their report and the question waiting', async () => {
    stubFetch([], [done])
    render(<WorkTab />)

    const row = await screen.findByTestId('work-finished-row')
    expect(within(row).getByText('hier 18:00')).toBeInTheDocument()
    expect(row).toHaveTextContent('Menus et liste prêts.')
    expect(within(row).getByText('Une question vous attend')).toBeInTheDocument()
    expect(row).toHaveTextContent('Une question vous attend : Je supprime les anciennes ?')
  })

  test('Arrêter moves a work to the finished ones', async () => {
    const user = userEvent.setup()
    const fetchMock = stubFetch([waiting], [])
    render(<WorkTab />)

    await user.click(await screen.findByRole('button', { name: 'Arrêter' }))

    expect(fetchMock).toHaveBeenCalledWith('/agent/work/w2/stop', expect.objectContaining({ method: 'POST' }))
    await waitFor(() => expect(screen.queryByTestId('work-row')).not.toBeInTheDocument())
    expect(await screen.findByTestId('work-finished-row')).toHaveTextContent('Remboursement de la mutuelle')
  })

  test('a work published on Mercure joins the list, then the finished ones', async () => {
    stubFetch([], [])
    render(<WorkTab />)
    await screen.findByText('Aucun travail en cours.')
    const feed = MockEventSource.instances[0]

    act(() => feed.onmessage?.({ data: JSON.stringify(running) } as MessageEvent))
    expect(await screen.findByTestId('work-row')).toHaveTextContent('Repas de la semaine')

    act(() => feed.onmessage?.({ data: JSON.stringify({ ...running, status: 'done', finishedAt: inDays(0, 10) }) } as MessageEvent))
    await waitFor(() => expect(screen.queryByTestId('work-row')).not.toBeInTheDocument())
    expect(screen.getByTestId('work-finished-row')).toBeInTheDocument()
  })
})
