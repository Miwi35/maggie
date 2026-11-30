import { describe, test, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ActivityJournal } from './ActivityJournal'
import type { Activity, ActivityEntry } from './activityJournal'

const notify = vi.fn()

vi.mock('react-admin', () => ({
  useNotify: () => notify,
}))

const MODELS = [
  { model: 'claude-sonnet', label: 'Sonnet', tokens: 38_000, costEur: 0.11 },
  { model: 'claude-haiku', label: 'Haiku', tokens: 3000, costEur: 0.01 },
]

const entry = (over: Partial<ActivityEntry>): ActivityEntry => ({
  id: 'x',
  kind: 'chat',
  trigger: 'message',
  status: 'completed',
  day: '2026-11-30',
  startedAt: '2026-11-30T09:15:00',
  durationMs: 6100,
  error: null,
  what: 'Voici votre agenda.',
  authorizedBy: { kind: 'owner_message', text: 'Mon agenda' },
  tokens: 41_000,
  costEur: 0.12,
  models: MODELS,
  calls: [{ name: 'get_events', count: 2, error: null }],
  ...over,
})

const PLANNING = entry({
  id: 'plan',
  kind: 'planning',
  trigger: 'planning',
  what: '1 proaction programmée',
  authorizedBy: { kind: 'instructions', count: 1 },
  calls: [{ name: 'list_instructions', count: 1, error: null }],
  instructions: 1,
  scheduled: [{ summary: 'Point du soir', scheduledAt: '2026-11-30T23:00:00' }],
})
const CHAT = entry({ id: 'chat' })
const PROACTION = entry({
  id: 'pro',
  kind: 'proaction',
  trigger: 'proaction',
  status: 'failed',
  error: 'LLM timeout',
  what: 'Digest',
  authorizedBy: { kind: 'instruction', text: 'Digest du matin' },
  calls: [{ name: 'get_events', count: 1, error: 'Agenda unavailable' }],
})
const NIGHT = entry({ id: 'night', kind: 'night', trigger: 'night', what: 'Nuit sans changement', authorizedBy: { kind: 'night' }, calls: [] })

const ACTIVITY: Activity = {
  days: [{ day: '2026-11-30', turns: 4, tokens: 164_000, costEur: 0.48 }],
  entries: [PLANNING, CHAT, PROACTION, NIGHT],
}

let calls: Array<{ method: string; url: string }>

function stubApi(activity: Activity = ACTIVITY) {
  calls = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const method = init?.method ?? 'GET'
      calls.push({ method, url: String(input) })
      if (method === 'POST') return new Response(JSON.stringify({ id: 'new-plan' }))
      return new Response(JSON.stringify(activity))
    }),
  )
}

const RELAUNCH = { name: 'Relancer la planification maintenant' }

describe('ActivityJournal', () => {
  beforeEach(() => notify.mockClear())
  afterEach(() => vi.unstubAllGlobals())

  test('shows the day header with turns tokens and cost', async () => {
    stubApi()
    render(<ActivityJournal />)

    const day = await screen.findByRole('region', { name: 'Lundi 30 novembre' })
    expect(within(day).getByText('4 tours')).toBeVisible()
    expect(within(day).getByText('164 k tokens')).toBeVisible()
    expect(within(day).getByText('0,48 €')).toBeVisible()
    expect(calls[0].url).toBe('/agent/activity?days=30')
  })

  test('shows one row per turn with its trigger pill', async () => {
    stubApi()
    render(<ActivityJournal />)

    const rows = await screen.findAllByTestId('activity-row')
    expect(rows).toHaveLength(4)
    expect(within(rows[0]).getByText('Planification')).toBeVisible()
    expect(within(rows[1]).getByText('Message')).toBeVisible()
    expect(within(rows[1]).getByText('votre message « Mon agenda »')).toBeVisible()
    expect(within(rows[1]).getByText('6,1 s')).toBeVisible()
    expect(within(rows[1]).getByText('41 k')).toBeVisible()
    expect(within(rows[1]).getByText('0,12 €')).toBeVisible()
    expect(within(rows[2]).getByText('Proaction')).toBeVisible()
    expect(within(rows[2]).getByText('consigne « Digest du matin »')).toBeVisible()
    expect(within(rows[3]).getByText('Nuit')).toBeVisible()
    expect(within(rows[3]).getByText('entretien de nuit')).toBeVisible()
  })

  test('unfolds a row with its calls and one line per model', async () => {
    stubApi()
    render(<ActivityJournal />)

    const row = (await screen.findAllByTestId('activity-row'))[1]
    await userEvent.click(within(row).getByText('Voici votre agenda.'))

    expect(within(row).getByText('get_events ×2')).toBeVisible()
    const sonnet = within(row).getByText('Sonnet').closest('[role=row]') as HTMLElement
    expect(sonnet).toHaveTextContent('38 k')
    expect(sonnet).toHaveTextContent('0,11 €')
    expect(within(row).getByText('Haiku')).toBeVisible()
  })

  test('offers the relaunch on a planning row only', async () => {
    stubApi()
    render(<ActivityJournal />)

    const rows = await screen.findAllByTestId('activity-row')
    expect(screen.queryByRole('button', RELAUNCH)).toBeNull()
    await userEvent.click(within(rows[1]).getByText('Voici votre agenda.'))
    expect(screen.queryByRole('button', RELAUNCH)).toBeNull()
    await userEvent.click(within(rows[0]).getByText('1 proaction programmée'))
    expect(screen.getByRole('button', RELAUNCH)).toBeVisible()
    expect(rows[0]).toHaveTextContent('Lu 1 consigne · programmé 1 proaction (Point du soir 23:00)')
  })

  test('relaunches the planning and unfolds the new row', async () => {
    stubApi()
    render(<ActivityJournal />)
    await userEvent.click(within((await screen.findAllByTestId('activity-row'))[0]).getByText('1 proaction programmée'))
    stubApi({ days: ACTIVITY.days, entries: [{ ...PLANNING, id: 'new-plan' }, ...ACTIVITY.entries] })

    await userEvent.click(screen.getByRole('button', RELAUNCH))

    await waitFor(() => expect(calls).toContainEqual({ method: 'POST', url: '/agent/journal/planning' }))
    await waitFor(() => expect(screen.getAllByTestId('activity-row')).toHaveLength(5))
    const [added, previous] = screen.getAllByTestId('activity-row')
    expect(within(added).getByText('Appels')).toBeVisible()
    expect(within(previous).queryByText('Appels')).toBeNull()
  })

  test('offers the relaunch in the empty state', async () => {
    stubApi({ days: [], entries: [] })
    render(<ActivityJournal />)

    expect(await screen.findByText('Rien au journal pour le moment.')).toBeVisible()
    expect(screen.getByRole('button', RELAUNCH)).toBeVisible()
  })

  test('shows the faulty tool and its error', async () => {
    stubApi()
    render(<ActivityJournal />)

    const row = (await screen.findAllByTestId('activity-row'))[2]
    await userEvent.click(within(row).getByText('LLM timeout'))

    const failing = within(row).getByTestId('activity-call')
    expect(failing).toHaveTextContent('get_events — Agenda unavailable')
  })

  test('notifies when the journal cannot be read', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('', { status: 500 })))
    render(<ActivityJournal />)

    await waitFor(() => expect(notify).toHaveBeenCalledWith('Le journal n’a pas pu être chargé', { type: 'error' }))
  })

  test('unfolds the turn given in the url', async () => {
    stubApi()
    render(<ActivityJournal focusTurn="pro" />)

    const rows = await screen.findAllByTestId('activity-row')
    expect(within(rows[2]).getByText('Appels')).toBeVisible()
    expect(within(rows[1]).queryByText('Appels')).toBeNull()
  })

  test('opens nothing for a turn the journal does not know', async () => {
    stubApi()
    render(<ActivityJournal focusTurn="unknown" />)

    await screen.findAllByTestId('activity-row')
    expect(screen.queryByText('Appels')).toBeNull()
  })
})
